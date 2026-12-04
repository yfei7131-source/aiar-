#!/usr/bin/env python3
"""
ZYD HALO EDA-03 — SI/PI-Disciplined Priority Net-Transactional 6L Router (`halo_v3_sipi_router.py`).

Upgrades `halo_v2_hybrid_router.py` (`EDA-02`) for R3 Phase A/B isolated experiments & Phase C `SNAP-1` execution:
  1. Stackup-disciplined reference & power planes (NO blind 6-layer full pours!):
       - `In1.Cu` (`GND` top return plane) + `In4.Cu` (`GND` bottom return plane)
       - `In3.Cu` (`VSYS` main power plane) + `In2.Cu` (`VBUS_5V` rail plane where multi-pin drops exist)
       - Zero indiscriminate full-board outer `F.Cu`/`B.Cu` pours; respects ME-01 `ANT1` 6L RF window,
         `DN_PCB1_1` datum notch, and `MK1`/`MK2` bottom-port acoustic gasket keepouts.
  2. Strict prohibition against daisy-chaining `GND` / `VSYS` / `VBUS_5V` / `V5_POGO_L` via long thin
     signal traces: power/ground pins connect ONLY via compliant inner planes + short wide (`>=0.18 mm`)
     fanout stubs + compliant `0.35/0.20 mm` through-vias (never self-enabling blind/buried/POFV).
  3. Priority ordered transactional execution:
       - P0: Reference/power planes (`In1/In4 GND`, `In3 VSYS`, `In2 VBUS_5V`) + through-via stitching
       - P1: `USB_DP` / `USB_DM` + `XTAL_P` / `XTAL_N` + `RF_50OHM` / `RF_ANT` dedicated continuous-geometry A*
       - P2: Signal-only `FastRoute v0.1.16` (`PLANE_IGNORE` enforced on all power/ground rails!) with
             all-or-nothing per-net DRC/warning rollback
       - P3: Signal-only `HALO` 6L continuous-geometry A* cleanup (power/ground excluded from thin routing)
             + newly added dangling-stub pruning + controlled `ZONE_FILLER` refill.
  4. Honors optional `00_MASTER`-signed `authorized_ripup_whitelist` JSON; defaults to strict `0` legacy mutations.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

EDA_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EDA_ROOT / "tools"))
sys.path.insert(0, str(EDA_ROOT / "EDA-02" / "scripts"))
sys.path.insert(0, str(EDA_ROOT / "EDA-03" / "tools"))

import router_6l_hdi as halo_r  # noqa: E402
import halo_v2_hybrid_router as hv2  # noqa: E402
import halo_patch_engine_v3 as hp3  # noqa: E402
import sipi_return_current_audit as sipi  # noqa: E402

FASTROUTE_CANDIDATES = [
    Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_eda02_candidates_src/fastroute-0.1.16/extracted/fastroute-0.1.16-linux-x64/fastroute"),
    Path(os.environ.get("FASTROUTE_BIN", "")) if os.environ.get("FASTROUTE_BIN") else Path("/nonexistent"),
]
PLANE_ONLY_RAILS = {"GND", "VSYS", "VBUS_5V", "V5_POGO_L"}
PRIORITY_HS_RF_NETS = ["USB_DP", "USB_DM", "XTAL_P", "XTAL_N", "RF_50OHM", "RF_ANT"]


def find_fastroute_bin() -> Optional[Path]:
    w = shutil.which("fastroute")
    if w:
        return Path(w)
    for c in FASTROUTE_CANDIDATES:
        if c.exists() and c.is_file():
            return c
    return None


def me01_keepouts_for_board(board_key: str) -> List[halo_r.KeepoutBox]:
    """ME-01 mechanical & RF keepouts (never bleeding PCB1 into PCB2)."""
    if board_key == "PCB1":
        return [
            halo_r.KeepoutBox("ANT1_RF_6L_WINDOW", 0.0, 0.0, 5.25, 4.10, {0, 1, 2, 3, 4, 5}, {"RF_ANT", "RF_50OHM", "GND"}),
            halo_r.KeepoutBox("DN_PCB1_1_DATUM_NOTCH", 18.65, 0.0, 20.35, 0.70, {0, 1, 2, 3, 4, 5}, set()),
            halo_r.KeepoutBox("MK1_ACOUSTIC_GASKET_BCU", 34.75, 0.95, 37.05, 3.25, {5}, {"GND"}),
        ]
    if board_key == "PCB2":
        return [
            halo_r.KeepoutBox("MK2_ACOUSTIC_GASKET_BCU", 5.05, 0.75, 7.35, 3.05, {5}, {"GND"}),
        ]
    return []


def add_sipi_disciplined_planes_and_stitch(
    pcb_path: Path,
    board_key: str,
    pro_bytes: bytes,
    dru_bytes: bytes,
) -> Dict[str, Any]:
    """
    P0: Stackup-disciplined inner reference & power planes (NO blind outer F.Cu/B.Cu full pours):
      - In1.Cu: GND (adjacent to F.Cu for RF_50OHM / USB / XTAL microstrip return)
      - In4.Cu: GND (adjacent to B.Cu for bottom high-speed return)
      - In3.Cu: VSYS (low-impedance main battery/system bus)
      - In2.Cu: VBUS_5V (charging rail plane outside RF window)
    Then stitches unconnected GND/VSYS/VBUS_5V pads via short >=0.18mm stubs + 0.35/0.20mm through-vias.
    """
    b = pcbnew.LoadBoard(str(pcb_path))
    bb = b.GetBoardEdgesBoundingBox()
    ox1 = round(pcbnew.ToMM(bb.GetLeft()) + 0.05, 2)
    oy1 = round(pcbnew.ToMM(bb.GetTop()) + 0.05, 2)
    ox2 = round(pcbnew.ToMM(bb.GetRight()) - 0.05, 2)
    oy2 = round(pcbnew.ToMM(bb.GetBottom()) - 0.05, 2)
    outline = (ox1, oy1, ox2, oy2)
    kos = me01_keepouts_for_board(board_key)

    if board_key == "PCB1":
        poly_gnd = [
            (0.30, 4.20), (5.35, 4.20), (5.35, 0.30), (18.60, 0.30),
            (18.60, 0.75), (20.40, 0.75), (20.40, 0.30), (ox2 - 0.30, 0.30),
            (ox2 - 0.30, oy2 - 0.30), (0.30, oy2 - 0.30),
        ]
        poly_pwr = [
            (5.35, 0.30), (18.60, 0.30), (18.60, 0.75), (20.40, 0.75),
            (20.40, 0.30), (ox2 - 0.30, 0.30), (ox2 - 0.30, oy2 - 0.30), (5.35, oy2 - 0.30),
        ]
    else:
        poly_gnd = [(ox1 + 0.30, oy1 + 0.30), (ox2 - 0.30, oy1 + 0.30), (ox2 - 0.30, oy2 - 0.30), (ox1 + 0.30, oy2 - 0.30)]
        poly_pwr = poly_gnd

    plane_specs = [
        ("GND", "In1.Cu", poly_gnd, "HALO_V3_GND_REF_IN1"),
        ("GND", "In4.Cu", poly_gnd, "HALO_V3_GND_REF_IN4"),
        ("VSYS", "In3.Cu", poly_pwr, "HALO_V3_VSYS_PWR_IN3"),
        ("VBUS_5V", "In2.Cu", poly_pwr, "HALO_V3_VBUS_PWR_IN2"),
    ]
    zones_added = []
    for net_name, lay_name, poly, zname in plane_specs:
        ni = b.FindNet(net_name)
        if not ni or ni.GetNetCode() <= 0:
            continue
        z = halo_r.add_bounded_copper_zone(b, net_name, lay_name, poly, clearance_mm=0.14, min_thickness_mm=0.10)
        z.SetZoneName(zname)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        zones_added.append({"name": zname, "net": net_name, "layer": lay_name})

    halo_r.refill_all_zones(b)
    idx = halo_r.SpatialBoardIndex(b, board_outline=outline, keepouts=kos)
    stitched_counts: Dict[str, int] = {}
    for net_name, lay_name in [("GND", "In1.Cu"), ("VSYS", "In3.Cu"), ("VBUS_5V", "In2.Cu")]:
        if not b.FindNet(net_name):
            continue
        li = halo_r.LAYER_NAME_TO_IDX[lay_name]
        zx1 = 5.35 if (board_key == "PCB1" and net_name in ("VSYS", "VBUS_5V")) else (ox1 + 0.30)
        stitched = halo_r.stitch_net_to_zone_layer(
            b, idx, net_name, li,
            (zx1, oy1 + 0.30, ox2 - 0.30, oy2 - 0.30),
            (ox1, oy1, ox2, oy2),
            width_mm=0.18,
        )
        stitched_counts[f"{net_name}@{lay_name}"] = len(stitched)

    halo_r.refill_all_zones(b)
    pcbnew.SaveBoard(str(pcb_path), b)
    pcb_path.with_suffix(".kicad_pro").write_bytes(pro_bytes)
    pcb_path.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    return {"zones_added": zones_added, "stitched_counts": stitched_counts}


def route_selected_signal_nets_astar(
    pcb_path: Path,
    board_key: str,
    allowed_nets: Optional[Set[str]],
    forbidden_nets: Set[str],
    pro_bytes: bytes,
    dru_bytes: bytes,
    max_states: int = 100000,
) -> Dict[str, Any]:
    """
    Continuous-geometry 6L island-to-island A* routing (with 0.025mm fine-grid fallback) strictly
    restricted to signal nets (`forbidden_nets` never routed with thin traces; `allowed_nets`
    optionally restricts to priority USB/XTAL/RF first).
    """
    b = pcbnew.LoadBoard(str(pcb_path))
    bb = b.GetBoardEdgesBoundingBox()
    outline = (
        round(pcbnew.ToMM(bb.GetLeft()), 2),
        round(pcbnew.ToMM(bb.GetTop()), 2),
        round(pcbnew.ToMM(bb.GetRight()), 2),
        round(pcbnew.ToMM(bb.GetBottom()), 2),
    )
    kos = me01_keepouts_for_board(board_key)
    sch_p = pcb_path.with_suffix(".kicad_sch")
    sch_bytes = sch_p.read_bytes() if sch_p.exists() else None

    rep = halo_r.execute_region_routing(
        pcb_path,
        pcb_path,
        region=outline,
        search_margin_mm=0.5,
        target_nets=allowed_nets,
        exclude_nets=forbidden_nets,
        grid_step_mm=0.05,
        max_states=max_states,
        keepouts=kos,
    )
    pcb_path.with_suffix(".kicad_pro").write_bytes(pro_bytes)
    pcb_path.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    if sch_bytes is not None:
        sch_p.write_bytes(sch_bytes)
    return {
        "routed_count": int(rep.get("routes_committed", 0)),
        "routed_nets": rep.get("routed_nets", []),
        "failed_nets": rep.get("unrouted_nets", []),
    }


def apply_authorized_whitelist_ripup(
    pcb_path: Path,
    whitelist_path: Path,
    pro_bytes: bytes,
    dru_bytes: bytes,
) -> Dict[str, Any]:
    wl = json.loads(whitelist_path.read_text(encoding="utf-8"))
    approval = wl.get("approval_id", "")
    if not approval or approval in ("NONE", "NONE_ZERO_MUTATION"):
        raise ValueError("Refusing to rip up legacy copper without valid approval_id in whitelist JSON!")
    req_t = Counter()
    for rt in wl.get("authorized_tracks", []):
        p1, p2 = (round(float(rt["x1"]), 4), round(float(rt["y1"]), 4)), (round(float(rt["x2"]), 4), round(float(rt["y2"]), 4))
        if p2 < p1:
            p1, p2 = p2, p1
        req_t[(rt["net"], rt["layer"], round(float(rt["width_mm"]), 4), p1, p2)] += 1
    b = pcbnew.LoadBoard(str(pcb_path))
    removed = 0
    for item in list(b.GetTracks()):
        if item.GetClass() == "PCB_TRACK":
            tk = hp3.track_key(b, item)
            if req_t.get(tk, 0) > 0:
                b.Remove(item)
                req_t[tk] -= 1
                removed += 1
    pcbnew.SaveBoard(str(pcb_path), b)
    pcb_path.with_suffix(".kicad_pro").write_bytes(pro_bytes)
    pcb_path.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    return {"approval_id": approval, "removed_tracks": removed}


def run_halo_v3_sipi(
    board_key: str,
    input_pcb: Path,
    output_pcb: Path,
    workdir: Path,
    fastroute_time_s: int = 75,
    whitelist_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
) -> Dict[str, Any]:
    workdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # Stage isolated copy with libraries so warning checks use exact R2 library resolution
    stage_pcb = hp3.stage_isolated_project(input_pcb, workdir / "stage", explicit_lib_root)
    pro_bytes = stage_pcb.with_suffix(".kicad_pro").read_bytes()
    dru_bytes = stage_pcb.with_suffix(".kicad_dru").read_bytes()

    ripup_info = {"approval_id": "NONE_ZERO_MUTATION", "removed_tracks": 0}
    if whitelist_path:
        ripup_info = apply_authorized_whitelist_ripup(stage_pcb, whitelist_path, pro_bytes, dru_bytes)

    b_init = pcbnew.LoadBoard(str(stage_pcb))
    protected_uuids = {t.m_Uuid.AsString() for t in b_init.GetTracks()}

    # Stage P0: Stackup-disciplined reference & power planes (In1/In4 GND, In3 VSYS, In2 VBUS_5V) + TH stitch
    t_p0 = time.time()
    p0_info = add_sipi_disciplined_planes_and_stitch(stage_pcb, board_key, pro_bytes, dru_bytes)
    hv2.prune_violating_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes, net_level_rollback=False)
    p0_s = round(time.time() - t_p0, 2)

    # Stage P1: Priority USB / XTAL / RF dedicated continuous-geometry A* BEFORE general signal routing!
    t_p1 = time.time()
    p1_uuids = {t.m_Uuid.AsString() for t in pcbnew.LoadBoard(str(stage_pcb)).GetTracks()}
    p1_info = route_selected_signal_nets_astar(
        stage_pcb, board_key,
        allowed_nets=set(PRIORITY_HS_RF_NETS),
        forbidden_nets=PLANE_ONLY_RAILS,
        pro_bytes=pro_bytes, dru_bytes=dru_bytes, max_states=120000,
    )
    hv2.prune_violating_new_copper(stage_pcb, p1_uuids, pro_bytes, dru_bytes, net_level_rollback=True)
    p1_s = round(time.time() - t_p1, 2)

    # Stage P2: Signal-only FastRoute v0.1.16 (PLANE_ONLY_RAILS strictly ignored so zero thin power daisy-chains!)
    t_p2 = time.time()
    fr_bin = find_fastroute_bin()
    p2_prune = {"rounds": 0, "pruned_new_items": 0, "rolled_back_nets": []}
    if fr_bin:
        b_p2 = pcbnew.LoadBoard(str(stage_pcb))
        p2_base_uuids = {t.m_Uuid.AsString() for t in b_p2.GetTracks()}
        for t in b_p2.GetTracks():
            t.SetLocked(True)
        for fp in b_p2.GetFootprints():
            fp.SetLocked(True)
        dsn_raw = workdir / f"{board_key}_p2_raw.dsn"
        pcbnew.ExportSpecctraDSN(b_p2, str(dsn_raw))
        locked_pcb = workdir / f"{board_key}_p2_locked.kicad_pcb"
        pcbnew.SaveBoard(str(locked_pcb), b_p2)
        locked_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
        locked_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)

        dsn_sig = workdir / f"{board_key}_p2_sig.dsn"
        patched_dsn, _ = hv2.inject_dru_rules_into_dsn(
            dsn_raw.read_text(encoding="utf-8", errors="replace"),
            board_key,
            ignore_nets=PLANE_ONLY_RAILS,
        )
        dsn_sig.write_text(patched_dsn, encoding="utf-8")
        ses_sig = workdir / f"{board_key}_p2_sig.ses"
        cmd_fr = [
            str(fr_bin), "-de", str(dsn_sig), "-do", str(ses_sig),
            "-mp", "25", "--multi-start=1", f"--max-time={fastroute_time_s}",
            "--router.autorouter.max_threads=4",
            "--router.autorouter.ignore_net_classes=PLANE_IGNORE",
            "--router.min_trace_width_um=95",
            "--router.copper_to_edge_clearance_um=220",
            "--router.max_bend_angle=45",
        ]
        if board_key == "PCB1":
            pf = workdir / "pairs.txt"
            pf.write_text("pair USB_DP USB_DM gap=0.10 skew=0.15\npair XTAL_P XTAL_N gap=0.10 skew=0.20\n", encoding="utf-8")
            cmd_fr.append(f"--pairs={pf}")
        subprocess.run(cmd_fr, capture_output=True, text=True, timeout=fastroute_time_s + 60)
        if ses_sig.exists() and ses_sig.stat().st_size > 100:
            b_ses = pcbnew.LoadBoard(str(locked_pcb))
            pcbnew.ImportSpecctraSES(b_ses, str(ses_sig))
            if list(b_ses.Zones()):
                pcbnew.ZONE_FILLER(b_ses).Fill(b_ses.Zones())
            pcbnew.SaveBoard(str(stage_pcb), b_ses)
            stage_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
            stage_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)
            p2_prune = hv2.prune_violating_new_copper(stage_pcb, p2_base_uuids, pro_bytes, dru_bytes, net_level_rollback=True)
    p2_s = round(time.time() - t_p2, 2)

    # Stage P3: Signal-only HALO 6L Continuous-Geometry A* Cleanup + Dangling Stub Prune
    t_p3 = time.time()
    p3_base_uuids = {t.m_Uuid.AsString() for t in pcbnew.LoadBoard(str(stage_pcb)).GetTracks()}
    p3_info = route_selected_signal_nets_astar(
        stage_pcb, board_key,
        allowed_nets=None,
        forbidden_nets=PLANE_ONLY_RAILS,
        pro_bytes=pro_bytes, dru_bytes=dru_bytes, max_states=100000,
    )
    hv2.prune_violating_new_copper(stage_pcb, p3_base_uuids, pro_bytes, dru_bytes, net_level_rollback=True)
    dangling_removed = hv2.prune_dangling_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes)

    # Also roll back any newly added net items or floating un-stitched zones participating in ANY DRC warning
    # (e.g. isolated_copper on an inner rail zone that 0 vias could stitch to, or hole_to_hole warning)
    for _ in range(5):
        dj_w = hv2.run_drc_quick(stage_pcb)
        warn_bad_uuids = set()
        for wv in dj_w.get("violations", []):
            if wv.get("severity") == "warning" and wv.get("type") not in ("lib_footprint_issues", "lib_footprint_mismatch"):
                for it in wv.get("items", []):
                    u = it.get("uuid")
                    if u and u not in protected_uuids:
                        warn_bad_uuids.add(u)
        if not warn_bad_uuids:
            break
        bw = pcbnew.LoadBoard(str(stage_pcb))
        removed_any = False
        for z in list(bw.Zones()):
            if z.m_Uuid.AsString() in warn_bad_uuids:
                bw.Remove(z)
                removed_any = True
        bad_wnets = {t.GetNetname() for t in bw.GetTracks() if t.m_Uuid.AsString() in warn_bad_uuids}
        w_del = [t for t in bw.GetTracks() if t.m_Uuid.AsString() not in protected_uuids and t.GetNetname() in bad_wnets]
        for t in w_del:
            bw.Delete(t)
            removed_any = True
        if not removed_any:
            break
        if list(bw.Zones()):
            pcbnew.ZONE_FILLER(bw).Fill(bw.Zones())
        pcbnew.SaveBoard(str(stage_pcb), bw)
        stage_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
        stage_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    hv2.prune_dangling_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes)

    # Final controlled KiCad 9 ZONE_FILLER refill
    b_fin = pcbnew.LoadBoard(str(stage_pcb))
    pcbnew.SaveBoard(str(stage_pcb), b_fin)
    stage_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
    stage_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    pre_refill_sha = hp3.sha256_file(stage_pcb)
    if list(b_fin.Zones()):
        pcbnew.ZONE_FILLER(b_fin).Fill(b_fin.Zones())
        pcbnew.SaveBoard(str(stage_pcb), b_fin)
        stage_pcb.with_suffix(".kicad_pro").write_bytes(pro_bytes)
        stage_pcb.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    post_refill_sha = hp3.sha256_file(stage_pcb)
    p3_s = round(time.time() - t_p3, 2)

    # Export v3 SHA-locked patch & validate via 7-gate atomic `apply_patch_v3`!
    cand_patch = workdir / f"{board_key}_v3_candidate_patch.json"
    hp3.export_patch_v3(input_pcb, stage_pcb, cand_patch, f"EDA03_ISOLATED_{board_key}_V3", whitelist_path, explicit_lib_root)
    gate_report = hp3.apply_patch_v3(input_pcb, cand_patch, output_pcb, explicit_lib_root=explicit_lib_root)

    # Run SI/PI + Return-Path + Blocker Audit on committed output_pcb (or stage_pcb if rolled back)
    drc_out_json = workdir / f"{board_key}_drc_final.json"
    cli_info = hp3.probe_kicad_cli()
    if gate_report.get("status") == "PASS" and output_pcb.exists():
        shutil.copy2(output_pcb, stage_pcb)
    hp3.run_native_drc_with_parity(stage_pcb, cli_info, drc_out_json)
    audit_target_pcb = output_pcb if (gate_report.get("status") == "PASS" and output_pcb.exists()) else stage_pcb
    sipi_report = sipi.audit_sipi_and_blockers(board_key, input_pcb, audit_target_pcb, drc_out_json)

    return {
        "board": board_key,
        "total_elapsed_s": round(time.time() - t0, 2),
        "stage_times_s": {"p0_planes_stitch": p0_s, "p1_priority_hs_rf": p1_s, "p2_fastroute_sig": p2_s, "p3_halo_astar_sig": p3_s},
        "ripup_whitelist": ripup_info,
        "p0_planes": p0_info,
        "p1_priority_hs_rf": p1_info,
        "p2_fastroute_pruned": p2_prune,
        "p3_astar_signals": {"routed_count": p3_info["routed_count"], "dangling_removed": dangling_removed},
        "refill_hashes": {"pre_refill_sha256": pre_refill_sha, "post_refill_sha256": post_refill_sha},
        "atomic_7gate_verification": gate_report,
        "sipi_and_blocker_audit": sipi_report,
        "candidate_patch_path": str(cand_patch),
        "candidate_patch_sha256": hp3.sha256_file(cand_patch),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="ZYD HALO EDA-03 SI/PI-Disciplined Priority 6L Router")
    ap.add_argument("--board-key", choices=["PCB1", "PCB2"], required=True)
    ap.add_argument("--input", "--pcb", "--target", dest="input", type=Path, required=True)
    ap.add_argument("--output", "--out", dest="output", type=Path, required=True)
    ap.add_argument("--workdir", type=Path, required=True)
    ap.add_argument("--fastroute-time", type=int, default=60)
    ap.add_argument("--whitelist", type=Path, default=None)
    ap.add_argument("--lib-root", type=Path, default=None)
    args = ap.parse_args()
    rep = run_halo_v3_sipi(args.board_key, args.input, args.output, args.workdir, args.fastroute_time, args.whitelist, args.lib_root)
    out_j = args.workdir / f"{args.board_key}_halo_v3_full_report.json"
    out_j.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "board": rep["board"],
        "gate_status": rep["atomic_7gate_verification"]["status"],
        "drc_before": rep["atomic_7gate_verification"].get("drc_before_err_short_warn_unconn"),
        "drc_after": rep["atomic_7gate_verification"].get("drc_after_err_short_warn_unconn"),
        "sipi_status": rep["sipi_and_blocker_audit"]["overall_sipi_status"],
        "plane_audit": rep["sipi_and_blocker_audit"]["plane_and_stackup_audit"]["status"],
        "thin_power_violations": len(rep["sipi_and_blocker_audit"]["power_integrity_audit"]["thin_power_daisy_chain_violations"]),
    }, indent=2, ensure_ascii=False))
    return 0 if rep["atomic_7gate_verification"]["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
