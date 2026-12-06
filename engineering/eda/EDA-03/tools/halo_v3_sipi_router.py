#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01-R1) — SI/PI-Disciplined Priority Net-Transactional 6L Router (`halo_v3_sipi_router.py` v3.1.1).

Upgraded for IC01-R1 cross-window alignment with `04_ME` (`MECHANICAL_INTERFACE.json` v2.0), `05_SCM`
(`pcb_process_matrix_r3.json`, `JLC06081H` 6L standard through-hole), and `01_QA` (`halo_patch_engine_v3.py` v3.1.1):
  1. Dynamic `04_ME` v2.0 mechanical/RF/acoustic keepouts (`--mech-spec`):
       - `PCB1`: `ANT1` 6L RF window, `DN_PCB1_1` datum notch, `MK1` Dia 0.90 mm NPTH & 2.20 mm `B.Cu` gasket keepout
         (dynamically anchored to `MK1` footprint coordinates `-0.75 mm` in X).
       - `PCB2`: `DN_PCB2_1` datum notch (`x=15.0 mm`), `MK2` Dia 0.90 mm NPTH & 2.20 mm `B.Cu` gasket keepout
         (dynamically follows `MK2` whether kept at `(6.20, 1.90)` or moved to `(24.50, 2.00)` under `ECO-ME-03`).
       - `PCB3`: `DN_PCB3_1` datum notch (`x=3.80 mm`), `ECO-ME-02` mid-mount USB-C U-slot (`x=4.80..13.90, y=2.75..7.40`
         + `0.30 mm` perimeter keepout).
       - Global `0.35 mm` top/bottom clamping-rail edge margin respected on ALL poured copper planes.
  2. Dynamic `05_SCM` `JLC06081H` stackup & process-tier compliance (`--process-manifest`, `--process-tier`):
       - `F.Cu` (`Sig1`): primary RF/high-speed signal & component layer (NO blind outer full pours).
       - `In1.Cu` (`GND2`): solid uninterrupted `GND` return plane.
       - `In2.Cu` (`Sig3`): reserved for high-density signal routing by default (`--in2-mode signal`), or localized
         `VBUS_5V` island around actual `VBUS_5V` pads only (`--in2-mode vbus_island`) — never blocking `Sig3`!
       - `In3.Cu` (`PWR4`): primary `VSYS` low-impedance power plane.
       - `In4.Cu` (`GND5`): solid uninterrupted `GND` return plane adjacent to `B.Cu`.
       - `B.Cu` (`Sig6`): secondary component/signal layer (NO blind outer full pours).
       - Defaults strictly to `R3_DEFAULT_6L_TH_STD` (`0.40/0.20 mm` through-vias, `via_in_pad_allowed=false`,
         no blind/buried/microvias unless explicitly unlocked by an approved `05_SCM` + `00_MASTER` process manifest).
  3. Strict anti-thin-power-daisy-chain enforcement (`PLANE_ONLY_RAILS` excluded from `FastRoute` & thin A* signal routing).
  4. Honors `00_MASTER`-signed `authorized_ripup_whitelist` (using safe KiCad 9 SWIG `b.Delete(item)`), defaulting to
     strict `0` legacy copper mutations.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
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
import halo_trust_core as htc  # noqa: E402
import sipi_return_current_audit as sipi  # noqa: E402

ROUTER_VERSION = "3.2.5"
FASTROUTE_CANDIDATES = [
    Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/_eda02_candidates_src/fastroute-0.1.16/extracted/fastroute-0.1.16-linux-x64/fastroute"),
    Path(os.environ.get("FASTROUTE_BIN", "")) if os.environ.get("FASTROUTE_BIN") else Path("/nonexistent"),
]
PLANE_ONLY_RAILS = {"GND", "VSYS", "VBUS_5V", "V5_POGO_L"}
PRIORITY_HS_RF_NETS = ["USB_DP", "USB_DM", "XTAL_P", "XTAL_N", "RF_50OHM", "RF_ANT", "I2C1_SCL", "I2C1_SDA"]


def find_fastroute_bin() -> Optional[Path]:
    w = shutil.which("fastroute")
    if w:
        return Path(w)
    for c in FASTROUTE_CANDIDATES:
        if c.exists() and c.is_file():
            return c
    return None


def load_me_keepouts_for_board(
    board_key: str,
    b: Optional[pcbnew.BOARD] = None,
    mech_spec_path: Optional[Path] = None,
) -> Tuple[List[halo_r.KeepoutBox], Dict[str, Any]]:
    """
    Dynamically loads `04_ME` (`MECHANICAL_INTERFACE.json` v2.0) keepouts for PCB1/PCB2/PCB3,
    anchoring MK1/MK2 NPTH + B.Cu gasket keepouts to live footprint coordinates on `b` when available.
    """
    mech = json.loads(mech_spec_path.read_text(encoding="utf-8")) if (mech_spec_path and mech_spec_path.exists()) else {}
    kz = mech.get("keepout_zones_and_mounting_holes", {})
    rail_margin = float(kz.get("edge_clamping_rail_keepouts", {}).get("top_and_bottom_edge_margin_mm", 0.35))
    edge_clr = float(mech.get("pcb_allowed_outlines_and_thickness", {}).get("stackup_spec", {}).get("min_copper_to_edge_mm", 0.25))

    kos: List[halo_r.KeepoutBox] = []
    meta: Dict[str, Any] = {
        "mech_spec_schema": mech.get("schema_version", "DEFAULT_ME02_V2_FALLBACK"),
        "mech_spec_sha256": hp3.sha256_file(mech_spec_path) if (mech_spec_path and mech_spec_path.exists()) else None,
        "top_bottom_rail_margin_mm": rail_margin,
        "min_copper_to_edge_mm": edge_clr,
        "datum_notches": [],
        "acoustic_ports": [],
    }

    # 1. ANT1 6L RF Keepout Window (PCB1 only)
    if board_key == "PCB1":
        rf = kz.get("rf_antenna_keepout", {}).get("pcb_rect_mm", {"x_min": 0.0, "x_max": 5.0, "y_min": 0.0, "y_max": 3.8})
        kos.append(
            halo_r.KeepoutBox(
                "ANT1_RF_6L_WINDOW",
                float(rf.get("x_min", 0.0)),
                float(rf.get("y_min", 0.0)),
                float(rf.get("x_max", 5.0)) + edge_clr,
                float(rf.get("y_max", 3.8)) + edge_clr,
                {0, 1, 2, 3, 4, 5},
                {"RF_ANT", "RF_50OHM", "GND"},
            )
        )

    # 2. Top-Edge Datum Notches (`DN_PCB1_1`, `DN_PCB2_1`, `DN_PCB3_1`)
    notches = kz.get("datum_alignment_notches_and_mounting_holes", {}).get("edge_datum_notches", [
        {"board": "PCB1", "notch_id": "DN_PCB1_1", "x_pcb_mm": 19.50, "width_mm": 1.20, "depth_mm": 0.45},
        {"board": "PCB2", "notch_id": "DN_PCB2_1", "x_pcb_mm": 15.00, "width_mm": 1.20, "depth_mm": 0.45},
        {"board": "PCB3", "notch_id": "DN_PCB3_1", "x_pcb_mm": 3.80, "width_mm": 1.20, "depth_mm": 0.45},
    ])
    for dn in notches:
        if dn.get("board") != board_key:
            continue
        cx = float(dn["x_pcb_mm"])
        hw = float(dn.get("width_mm", 1.20)) / 2.0 + edge_clr
        depth = float(dn.get("depth_mm", 0.45)) + edge_clr
        kos.append(halo_r.KeepoutBox(dn.get("notch_id", f"DN_{board_key}"), cx - hw, 0.0, cx + hw, depth, {0, 1, 2, 3, 4, 5}, set()))
        meta["datum_notches"].append({"id": dn.get("notch_id"), "x_span_mm": [round(cx - hw, 3), round(cx + hw, 3)], "y_max_mm": round(depth, 3)})

    # 3. Bottom-Port MEMS Acoustic NPTH + B.Cu Gasket Keepout (`MK1` on PCB1, `MK2` on PCB2)
    def _find_fp_xy(ref: str) -> Optional[Tuple[float, float]]:
        if b is None:
            return None
        for fp in b.GetFootprints():
            if fp.GetReference() == ref:
                p = fp.GetPosition()
                return (round(pcbnew.ToMM(p.x), 3), round(pcbnew.ToMM(p.y), 3))
        return None

    mic_defs = [
        ("PCB1", "MK1", (35.90, 2.10), -0.75, 0.90, 2.20),
        ("PCB2", "MK2", (6.20, 1.90), -0.75, 0.90, 2.20),
    ]
    for bkey, mref, fallback_xy, dx_npth, npth_dia, gasket_dia in mic_defs:
        if board_key != bkey:
            continue
        live_xy = _find_fp_xy(mref) or fallback_xy
        nx = round(live_xy[0] + dx_npth, 3)
        ny = round(live_xy[1], 3)
        r_npth = npth_dia / 2.0 + 0.20  # 0.90mm NPTH + 0.20mm hole clearance on all 6 layers
        r_gasket = gasket_dia / 2.0     # 2.20mm acoustic gasket ring on B.Cu
        kos.append(halo_r.KeepoutBox(f"{mref}_NPTH_6L", nx - r_npth, ny - r_npth, nx + r_npth, ny + r_npth, {0, 1, 2, 3, 4, 5}, set()))
        kos.append(halo_r.KeepoutBox(f"{mref}_ACOUSTIC_GASKET_BCU", nx - r_gasket, ny - r_gasket, nx + r_gasket, ny + r_gasket, {5}, {"GND"}))
        meta["acoustic_ports"].append({"ref": mref, "fp_xy_mm": list(live_xy), "npth_xy_mm": [nx, ny], "npth_dia_mm": npth_dia, "gasket_dia_mm": gasket_dia})

    # 4. PCB3 Mid-Mount USB-C U-Slot Cutout (`ECO-ME-02`)
    if board_key == "PCB3":
        u_cut = mech.get("pcb_allowed_outlines_and_thickness", {}).get("PCB3_Right_Tail_USBC", {}).get("mandatory_midmount_usbc_cutout_for_window00", {})
        xs = u_cut.get("cutout_x_span_pcb_mm", [4.80, 13.90])
        ys = u_cut.get("cutout_y_span_pcb_mm", [2.75, 7.40])
        pad_clr = 0.30
        kos.append(halo_r.KeepoutBox("PCB3_USBC_MIDMOUNT_USLOT", float(xs[0]) - pad_clr, float(ys[0]) - pad_clr, float(xs[1]) + pad_clr, float(ys[1]), {0, 1, 2, 3, 4, 5}, set()))

    meta["keepout_count"] = len(kos)
    return kos, meta


def me01_keepouts_for_board(board_key: str) -> List[halo_r.KeepoutBox]:
    """Backward-compatible wrapper returning default ME-02 v2.0 keepouts."""
    kos, _ = load_me_keepouts_for_board(board_key, b=None, mech_spec_path=None)
    return kos


def _build_plane_polygon(
    board_key: str,
    outline: Tuple[float, float, float, float],
    rail_margin: float,
    edge_clr: float,
    datum_notches: List[Dict[str, Any]],
    exclude_ant_full_x: bool = False,
) -> List[Tuple[float, float]]:
    ox1, oy1, ox2, oy2 = outline
    x_left = max(ox1 + edge_clr, 5.35 if (board_key == "PCB1" and exclude_ant_full_x) else ox1 + edge_clr)
    x_right = ox2 - edge_clr
    y_top = oy1 + max(rail_margin, edge_clr)
    y_bot = oy2 - max(rail_margin, edge_clr)

    # Start along top edge (respecting ANT1 notch on PCB1 and top-edge datum notch on PCB1/2/3)
    top_pts: List[Tuple[float, float]] = []
    if board_key == "PCB1" and not exclude_ant_full_x:
        top_pts.extend([(x_left, 4.15), (5.35, 4.15), (5.35, y_top)])
    else:
        top_pts.append((x_left, y_top))

    for dn in sorted(datum_notches, key=lambda d: d["x_span_mm"][0]):
        dx1, dx2 = dn["x_span_mm"]
        dy = max(y_top, float(dn["y_max_mm"]) + 0.05)
        if dx1 > top_pts[-1][0] and dx2 < x_right:
            top_pts.extend([(dx1, y_top), (dx1, dy), (dx2, dy), (dx2, y_top)])

    top_pts.extend([(x_right, y_top), (x_right, y_bot), (x_left, y_bot)])
    return [(round(x, 3), round(y, 3)) for x, y in top_pts]


def _vbus_local_island_polygon(
    b: pcbnew.BOARD,
    outline: Tuple[float, float, float, float],
    rail_margin: float,
    edge_clr: float,
    board_key: str,
) -> Optional[List[Tuple[float, float]]]:
    """Builds a localized `VBUS_5V` island bounding only actual `VBUS_5V` pads so `In2.Cu` (`Sig3`) stays open."""
    pts = []
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == "VBUS_5V":
                p = pad.GetPosition()
                pts.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)))
    if len(pts) < 2:
        return None
    ox1, oy1, ox2, oy2 = outline
    x_min = max(5.40 if board_key == "PCB1" else (ox1 + edge_clr), min(p[0] for p in pts) - 1.2)
    x_max = min(ox2 - edge_clr, max(p[0] for p in pts) + 1.2)
    y_min = max(oy1 + rail_margin, min(p[1] for p in pts) - 1.0)
    y_max = min(oy2 - rail_margin, max(p[1] for p in pts) + 1.0)
    if (x_max - x_min) < 1.0 or (y_max - y_min) < 1.0:
        return None
    return [
        (round(x_min, 3), round(y_min, 3)),
        (round(x_max, 3), round(y_min, 3)),
        (round(x_max, 3), round(y_max, 3)),
        (round(x_min, 3), round(y_max, 3)),
    ]


def add_sipi_disciplined_planes_and_stitch(
    pcb_path: Path,
    board_key: str,
    pro_bytes: bytes,
    dru_bytes: bytes,
    mech_spec_path: Optional[Path] = None,
    process_rules: Optional[Dict[str, Any]] = None,
    in2_mode: str = "signal",
) -> Dict[str, Any]:
    """
    P0: `JLC06081H`-compliant inner reference & power planes (NO blind outer `F.Cu`/`B.Cu` full pours):
      - `In1.Cu` (`GND2`): solid GND reference plane respecting `ANT1`, `DN_*`, `0.35 mm` rail margin.
      - `In4.Cu` (`GND5`): solid GND return plane adjacent to `B.Cu`.
      - `In3.Cu` (`PWR4`): primary `VSYS` power plane.
      - `In2.Cu` (`Sig3`): kept free for high-density signals (`in2_mode="signal"`, default) OR localized `VBUS_5V`
        copper island (`in2_mode="vbus_island"`).
    """
    b = pcbnew.LoadBoard(str(pcb_path))
    bb = b.GetBoardEdgesBoundingBox()
    ox1 = round(pcbnew.ToMM(bb.GetLeft()) + 0.05, 2)
    oy1 = round(pcbnew.ToMM(bb.GetTop()) + 0.05, 2)
    ox2 = round(pcbnew.ToMM(bb.GetRight()) - 0.05, 2)
    oy2 = round(pcbnew.ToMM(bb.GetBottom()) - 0.05, 2)
    outline = (ox1, oy1, ox2, oy2)
    kos, me_meta = load_me_keepouts_for_board(board_key, b=b, mech_spec_path=mech_spec_path)
    rail_m = me_meta["top_bottom_rail_margin_mm"]
    edge_c = me_meta["min_copper_to_edge_mm"]

    poly_gnd = _build_plane_polygon(board_key, outline, rail_m, edge_c, me_meta["datum_notches"], exclude_ant_full_x=False)
    poly_pwr = _build_plane_polygon(board_key, outline, rail_m, edge_c, me_meta["datum_notches"], exclude_ant_full_x=True)

    plane_specs: List[Tuple[str, str, List[Tuple[float, float]], str]] = [
        ("GND", "In1.Cu", poly_gnd, "HALO_V3_GND2_REF_IN1"),
        ("GND", "In4.Cu", poly_gnd, "HALO_V3_GND5_REF_IN4"),
        ("VSYS", "In3.Cu", poly_pwr, "HALO_V3_VSYS_PWR4_IN3"),
    ]
    if in2_mode == "vbus_island":
        vbus_poly = _vbus_local_island_polygon(b, outline, rail_m, edge_c, board_key)
        if vbus_poly:
            plane_specs.append(("VBUS_5V", "In2.Cu", vbus_poly, "HALO_V3_VBUS_ISLAND_IN2"))
    elif in2_mode == "vbus_full":
        plane_specs.append(("VBUS_5V", "In2.Cu", poly_pwr, "HALO_V3_VBUS_PWR_IN2"))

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
    stitch_targets = [("GND", "In1.Cu"), ("VSYS", "In3.Cu")]
    if in2_mode in ("vbus_island", "vbus_full"):
        stitch_targets.append(("VBUS_5V", "In2.Cu"))

    for net_name, lay_name in stitch_targets:
        if not b.FindNet(net_name):
            continue
        li = halo_r.LAYER_NAME_TO_IDX[lay_name]
        zx1 = 5.35 if (board_key == "PCB1" and net_name in ("VSYS", "VBUS_5V")) else (ox1 + edge_c)
        stitched = halo_r.stitch_net_to_zone_layer(
            b, idx, net_name, li,
            (zx1, oy1 + rail_m, ox2 - edge_c, oy2 - rail_m),
            (ox1, oy1, ox2, oy2),
            width_mm=0.20,
        )
        stitched_counts[f"{net_name}@{lay_name}"] = len(stitched)

    halo_r.refill_all_zones(b)
    pcbnew.SaveBoard(str(pcb_path), b)
    pcb_path.with_suffix(".kicad_pro").write_bytes(pro_bytes)
    pcb_path.with_suffix(".kicad_dru").write_bytes(dru_bytes)
    return {
        "stackup_code": "JLC06081H",
        "in2_mode": in2_mode,
        "process_tier_id": (process_rules or {}).get("tier_id", "R3_DEFAULT_6L_TH_STD"),
        "mech_keepouts_applied": me_meta,
        "zones_added": zones_added,
        "stitched_counts": stitched_counts,
    }


def route_selected_signal_nets_astar(
    pcb_path: Path,
    board_key: str,
    allowed_nets: Optional[Set[str]],
    forbidden_nets: Set[str],
    pro_bytes: bytes,
    dru_bytes: bytes,
    max_states: int = 100000,
    mech_spec_path: Optional[Path] = None,
    stage_tx_ctx: Optional[htc.StageTransactionContext] = None,
) -> Dict[str, Any]:
    b = pcbnew.LoadBoard(str(pcb_path))
    bb = b.GetBoardEdgesBoundingBox()
    outline = (
        round(pcbnew.ToMM(bb.GetLeft()), 2),
        round(pcbnew.ToMM(bb.GetTop()), 2),
        round(pcbnew.ToMM(bb.GetRight()), 2),
        round(pcbnew.ToMM(bb.GetBottom()), 2),
    )
    kos, _ = load_me_keepouts_for_board(board_key, b=b, mech_spec_path=mech_spec_path)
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
        stage_tx_ctx=stage_tx_ctx,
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
    auth_manifest_path: Path,
    trusted_baseline_path: Path,
    target_manifest_path: Path,
    pro_bytes: bytes,
    dru_bytes: bytes,
    trust_root: htc.TrustRootContext,
    explicit_lib_root: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    governed_target_pcb: Optional[Path] = None,
    governed_output_pcb: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
    stage_tx_ctx: Optional[Any] = None,
) -> Dict[str, Any]:
    """Applies ONLY Ed25519-verified MASTER rip-ups bound to pinned trust root & live UUIDs (v3.2.4)."""
    b = pcbnew.LoadBoard(str(pcb_path))
    ref_pcb = governed_target_pcb or pcb_path
    live_m = hp3.build_target_manifest(ref_pcb, b, explicit_lib_root)
    ext_tm = json.loads(target_manifest_path.read_text(encoding="utf-8"))
    auth_obj = json.loads(auth_manifest_path.read_text(encoding="utf-8"))
    req_t = [o for o in auth_obj.get("authorized_objects", []) if o.get("object_type") == "PCB_TRACK"]
    req_v = [o for o in auth_obj.get("authorized_objects", []) if o.get("object_type") == "PCB_VIA"]
    req_a = [o for o in auth_obj.get("authorized_objects", []) if o.get("object_type") == "PCB_ARC"]
    ok, err_code, info = hp3.verify_signed_patch_authorization(
        auth_manifest_path=auth_manifest_path,
        trusted_baseline_path=trusted_baseline_path,
        target_manifest_path=target_manifest_path,
        patch_path=None,
        live_manifest=live_m,
        b_live=b,
        req_tracks=req_t,
        req_vias=req_v,
        req_arcs=req_a,
        external_target_manifest=ext_tm,
        trust_root=trust_root,
        replay_ledger_path=replay_ledger_path,
        base_operation="route_region",
        target_pcb_path=ref_pcb,
        output_pcb_path=governed_output_pcb,
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )
    if not ok:
        raise ValueError(f"External rip-up authorization rejected ({err_code}): {info}")

    uids = set(info["approved_track_uuids"]) | set(info["approved_via_uuids"]) | set(info["approved_arc_uuids"])
    to_del = [item for item in list(b.GetTracks()) if item.m_Uuid.AsString() in uids]
    for item in to_del:
        b.Delete(item)
    if stage_tx_ctx is not None:
        htc.verify_active_stage_context(stage_tx_ctx, pcb_path)
    pcbnew.SaveBoard(str(pcb_path), b)
    htc._atomic_write_bytes_no_follow(pcb_path.with_suffix(".kicad_pro"), pro_bytes)
    htc._atomic_write_bytes_no_follow(pcb_path.with_suffix(".kicad_dru"), dru_bytes)
    return {
        "approval_id": info["approval_id"],
        "auth_manifest_sha256": info["auth_manifest_sha256"],
        "removed_objects": len(to_del),
    }


def run_halo_v3_sipi(
    board_key: str,
    input_pcb: Path,
    output_pcb: Path,
    workdir: Path,
    fastroute_time_s: int = 75,
    whitelist_path: Optional[Path] = None,
    explicit_lib_root: Optional[Path] = None,
    mech_spec_path: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    process_tier: str = "R3_DEFAULT_6L_TH_STD",
    in2_mode: str = "signal",
    target_manifest_path: Optional[Path] = None,
    trusted_baseline_path: Optional[Path] = None,
    replay_ledger_path: Optional[Path] = None,
    isolated_test_mode: bool = False,
    isolated_test_trust_root: Optional[Path] = None,
    platform_admission_path: Optional[Path] = None,
    formal_target_clearance_path: Optional[Path] = None,
    isolated_test_qa_trust_root: Optional[Path] = None,
    replay_checkpoint_path: Optional[Path] = None,
) -> Dict[str, Any]:
    t0 = time.time()
    proc_rules = hp3.load_process_rules_from_manifest(process_manifest, process_tier)

    # V311-TRUST-01 + V320-PATH-01/02: Load pinned trust root & validate workdir/targets BEFORE staging!
    ok_wd, err_wd, det_wd = htc.validate_auxiliary_output_path(
        workdir / f"{board_key}_halo_v3_full_report.json",
        input_paths=[input_pcb, output_pcb, target_manifest_path, whitelist_path, trusted_baseline_path, replay_ledger_path, replay_checkpoint_path, platform_admission_path, formal_target_clearance_path, isolated_test_qa_trust_root],
        isolated_test_mode=isolated_test_mode,
        purpose="sipi_router_workdir",
    )
    if not ok_wd:
        return {
            "router_version": ROUTER_VERSION,
            "board": board_key,
            "atomic_8gate_verification": {
                "status": "FAIL",
                "exit_code": htc.EXIT_FAIL,
                "failure_code": err_wd or "WORKDIR_PATH_REJECTED",
                "detail": det_wd,
            },
            "sipi_and_blocker_audit": {"overall_sipi_status": "NOT_RUN", "plane_and_stackup_audit": {"status": "NOT_RUN"}, "power_integrity_audit": {"thin_power_daisy_chain_violations": []}},
        }

    trust_ctx, tr_err, tr_rc, tr_det = htc.load_pinned_trust_root(
        isolated_test_mode=isolated_test_mode,
        isolated_test_trust_root=isolated_test_trust_root,
        target_paths_to_guard=[input_pcb, output_pcb],
    )
    if trust_ctx is None:
        return {
            "router_version": ROUTER_VERSION,
            "board": board_key,
            "atomic_8gate_verification": {
                "status": "BLOCKED" if tr_rc == htc.EXIT_BLOCKED else "FAIL",
                "exit_code": tr_rc,
                "failure_code": tr_err,
                "detail": tr_det,
            },
            "sipi_and_blocker_audit": {"overall_sipi_status": "NOT_RUN", "plane_and_stackup_audit": {"status": "NOT_RUN"}, "power_integrity_audit": {"thin_power_daisy_chain_violations": []}},
        }

    ok_tm_env, err_tm_env, ext_tm_obj, _ = htc.verify_signed_target_manifest_envelope(
        target_manifest_path=target_manifest_path, patch_path=None, trust_root=trust_ctx
    )
    if not ok_tm_env or ext_tm_obj is None:
        return {
            "router_version": ROUTER_VERSION,
            "board": board_key,
            "atomic_8gate_verification": {"status": "FAIL", "exit_code": htc.EXIT_FAIL, "failure_code": err_tm_env},
            "sipi_and_blocker_audit": {"overall_sipi_status": "NOT_RUN", "plane_and_stackup_audit": {"status": "NOT_RUN"}, "power_integrity_audit": {"thin_power_daisy_chain_violations": []}},
        }

    b_precheck = pcbnew.LoadBoard(str(input_pcb))
    live_m_pre = hp3.build_target_manifest(input_pcb, b_precheck, explicit_lib_root, process_manifest)
    ok_tm, err_tm, det_tm = hp3.validate_target_manifest_strict(ext_tm_obj, live_m_pre, "EXTERNAL_TARGET_MANIFEST", require_schema_version=True)
    if not ok_tm:
        return {
            "router_version": ROUTER_VERSION,
            "board": board_key,
            "atomic_8gate_verification": {"status": "FAIL", "exit_code": htc.EXIT_FAIL, "failure_code": err_tm, "mismatches": det_tm},
            "sipi_and_blocker_audit": {"overall_sipi_status": "NOT_RUN", "plane_and_stackup_audit": {"status": "NOT_RUN"}, "power_integrity_audit": {"thin_power_daisy_chain_violations": []}},
        }

    live_hashes = {
        "pcb_sha256": live_m_pre["target_pcb_sha256"],
        "sch_sha256": live_m_pre["target_sch_sha256"],
        "pro_sha256": live_m_pre["target_pro_sha256"],
        "dru_sha256": live_m_pre["target_dru_sha256"],
        "netlist_sha256": live_m_pre["qa_canonical_netlist_sha256"],
        "fp_lib_table_sha256": live_m_pre.get("fp_lib_table_sha256"),
        "footprints_tree_sha256": live_m_pre.get("footprint_libs_digest"),
    }
    ok_au, err_au, au_info = htc.verify_signed_authorization_bundle(
        auth_manifest_path=whitelist_path,
        trusted_baseline_path=trusted_baseline_path,
        target_manifest_path=target_manifest_path,
        target_manifest_obj=ext_tm_obj,
        trust_root=trust_ctx,
        required_operations={"route_region"},
        live_target_hashes=live_hashes,
        replay_ledger_path=replay_ledger_path,
        target_pcb_path=input_pcb,
        output_paths=[output_pcb],
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )
    if not ok_au:
        rec_rc = int(au_info.get("recommended_exit_code", htc.EXIT_FAIL)) if isinstance(au_info, dict) else htc.EXIT_FAIL
        return {
            "router_version": ROUTER_VERSION,
            "board": board_key,
            "atomic_8gate_verification": {"status": "BLOCKED" if rec_rc == htc.EXIT_BLOCKED else "FAIL", "exit_code": rec_rc, "failure_code": err_au, "detail": au_info},
            "sipi_and_blocker_audit": {"overall_sipi_status": "NOT_RUN", "plane_and_stackup_audit": {"status": "NOT_RUN"}, "power_integrity_audit": {"thin_power_daisy_chain_violations": []}},
        }

    snap_ver = str(ext_tm_obj.get("snapshot_version") or "PRE-SNAP")
    workdir.mkdir(parents=True, exist_ok=True)
    stage_pcb = hp3.stage_isolated_project(input_pcb, workdir / "stage", explicit_lib_root)
    pro_bytes = stage_pcb.with_suffix(".kicad_pro").read_bytes()
    dru_bytes = stage_pcb.with_suffix(".kicad_dru").read_bytes()

    with htc.open_verified_stage_context(workdir / "stage", au_info, "route_region") as stage_ctx:
        ripup_info = {"approval_id": au_info["approval_id"], "removed_objects": 0}
        if whitelist_path and au_info["auth_obj"].get("authorized_objects"):
            ripup_info = apply_authorized_whitelist_ripup(
                stage_pcb, whitelist_path, trusted_baseline_path, target_manifest_path,
                pro_bytes, dru_bytes, trust_ctx, explicit_lib_root, replay_ledger_path,
                governed_target_pcb=input_pcb, governed_output_pcb=output_pcb,
                platform_admission_path=platform_admission_path,
                formal_target_clearance_path=formal_target_clearance_path,
                isolated_test_qa_trust_root=isolated_test_qa_trust_root,
                replay_checkpoint_path=replay_checkpoint_path,
                stage_tx_ctx=stage_ctx,
            )

        b_init = pcbnew.LoadBoard(str(stage_pcb))
        protected_uuids = {t.m_Uuid.AsString() for t in b_init.GetTracks()}

        # Stage P0: JLC06081H stackup-disciplined reference & power planes + TH stitch
        t_p0 = time.time()
        p0_info = add_sipi_disciplined_planes_and_stitch(
            stage_pcb, board_key, pro_bytes, dru_bytes,
            mech_spec_path=mech_spec_path, process_rules=proc_rules, in2_mode=in2_mode,
        )
        hv2.prune_violating_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes, net_level_rollback=False, stage_tx_ctx=stage_ctx)
        p0_s = round(time.time() - t_p0, 2)

        # Stage P1: Priority USB / XTAL / RF / I2C1 dedicated continuous-geometry A* BEFORE general signals
        t_p1 = time.time()
        p1_uuids = {t.m_Uuid.AsString() for t in pcbnew.LoadBoard(str(stage_pcb)).GetTracks()}
        p1_info = route_selected_signal_nets_astar(
            stage_pcb, board_key,
            allowed_nets=set(PRIORITY_HS_RF_NETS),
            forbidden_nets=PLANE_ONLY_RAILS,
            pro_bytes=pro_bytes, dru_bytes=dru_bytes, max_states=120000,
            mech_spec_path=mech_spec_path,
            stage_tx_ctx=stage_ctx,
        )
        hv2.prune_violating_new_copper(stage_pcb, p1_uuids, pro_bytes, dru_bytes, net_level_rollback=True, stage_tx_ctx=stage_ctx)
        p1_s = round(time.time() - t_p1, 2)

        # Stage P2: Signal-only FastRoute v0.1.16 (PLANE_ONLY_RAILS strictly ignored!)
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
                "--router.copper_to_edge_clearance_um=250",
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
                p2_prune = hv2.prune_violating_new_copper(stage_pcb, p2_base_uuids, pro_bytes, dru_bytes, net_level_rollback=True, stage_tx_ctx=stage_ctx)
        p2_s = round(time.time() - t_p2, 2)

        # Stage P3: Signal-only HALO 6L A* Cleanup + Dangling Stub & Floating Zone Prune
        t_p3 = time.time()
        p3_base_uuids = {t.m_Uuid.AsString() for t in pcbnew.LoadBoard(str(stage_pcb)).GetTracks()}
        p3_info = route_selected_signal_nets_astar(
            stage_pcb, board_key,
            allowed_nets=None,
            forbidden_nets=PLANE_ONLY_RAILS,
            pro_bytes=pro_bytes, dru_bytes=dru_bytes, max_states=100000,
            mech_spec_path=mech_spec_path,
            stage_tx_ctx=stage_ctx,
        )
        hv2.prune_violating_new_copper(stage_pcb, p3_base_uuids, pro_bytes, dru_bytes, net_level_rollback=True, stage_tx_ctx=stage_ctx)
        dangling_removed = hv2.prune_dangling_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes, stage_tx_ctx=stage_ctx)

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
                    bw.Delete(z)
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
            htc.verify_active_stage_context(stage_ctx, stage_pcb)
            pcbnew.SaveBoard(str(stage_pcb), bw)
            htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_pro"), pro_bytes)
            htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_dru"), dru_bytes)
        hv2.prune_dangling_new_copper(stage_pcb, protected_uuids, pro_bytes, dru_bytes, stage_tx_ctx=stage_ctx)

        # Final controlled KiCad 9 ZONE_FILLER refill
        b_fin = pcbnew.LoadBoard(str(stage_pcb))
        htc.verify_active_stage_context(stage_ctx, stage_pcb)
        pcbnew.SaveBoard(str(stage_pcb), b_fin)
        htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_pro"), pro_bytes)
        htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_dru"), dru_bytes)
        pre_refill_sha = hp3.sha256_file(stage_pcb)
        if list(b_fin.Zones()):
            pcbnew.ZONE_FILLER(b_fin).Fill(b_fin.Zones())
            htc.verify_active_stage_context(stage_ctx, stage_pcb)
            pcbnew.SaveBoard(str(stage_pcb), b_fin)
            htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_pro"), pro_bytes)
            htc._atomic_write_bytes_no_follow(stage_pcb.with_suffix(".kicad_dru"), dru_bytes)
        post_refill_sha = hp3.sha256_file(stage_pcb)
        p3_s = round(time.time() - t_p3, 2)

    # Export v3 SHA-locked patch & validate via 8-gate atomic `apply_patch_v3`!
    cand_patch = workdir / f"{board_key}_v3_candidate_patch.json"
    hp3.export_patch_v3(
        input_pcb, stage_pcb, cand_patch, f"EDA03_ISOLATED_{board_key}_V3",
        whitelist_path, explicit_lib_root, process_manifest, snapshot_version=snap_ver,
    )
    gate_report = hp3.apply_patch_v3(
        input_pcb, cand_patch, output_pcb,
        explicit_lib_root=explicit_lib_root,
        process_manifest=process_manifest,
        process_tier=process_tier,
        strict_sipi=True,
        target_manifest_path=target_manifest_path,
        auth_manifest_path=whitelist_path,
        trusted_baseline_path=trusted_baseline_path,
        replay_ledger_path=replay_ledger_path,
        isolated_test_mode=isolated_test_mode,
        isolated_test_trust_root=isolated_test_trust_root,
        base_operation="route_region",
        platform_admission_path=platform_admission_path,
        formal_target_clearance_path=formal_target_clearance_path,
        isolated_test_qa_trust_root=isolated_test_qa_trust_root,
        replay_checkpoint_path=replay_checkpoint_path,
    )

    # Run SI/PI + Return-Path + Blocker Audit
    drc_out_json = workdir / f"{board_key}_drc_final.json"
    cli_info = hp3.probe_kicad_cli()
    if gate_report.get("status") == "PASS" and output_pcb.exists():
        shutil.copy2(output_pcb, stage_pcb)
    hp3.run_native_drc_with_parity(stage_pcb, cli_info, drc_out_json)
    audit_target_pcb = output_pcb if (gate_report.get("status") == "PASS" and output_pcb.exists()) else stage_pcb
    sipi_report = sipi.audit_sipi_and_blockers(
        board_key, input_pcb, audit_target_pcb, drc_out_json,
        mech_spec_path=mech_spec_path, process_manifest=process_manifest, process_tier=process_tier,
    )

    return {
        "router_version": ROUTER_VERSION,
        "board": board_key,
        "total_elapsed_s": round(time.time() - t0, 2),
        "stage_times_s": {"p0_planes_stitch": p0_s, "p1_priority_hs_rf": p1_s, "p2_fastroute_sig": p2_s, "p3_halo_astar_sig": p3_s},
        "ripup_whitelist": ripup_info,
        "p0_planes": p0_info,
        "p1_priority_hs_rf": p1_info,
        "p2_fastroute_pruned": p2_prune,
        "p3_astar_signals": {"routed_count": p3_info["routed_count"], "dangling_removed": dangling_removed},
        "refill_hashes": {"pre_refill_sha256": pre_refill_sha, "post_refill_sha256": post_refill_sha},
        "atomic_8gate_verification": gate_report,
        "sipi_and_blocker_audit": sipi_report,
        "candidate_patch_path": str(cand_patch),
        "candidate_patch_sha256": hp3.sha256_file(cand_patch),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=f"ZYD HALO EDA-03 SI/PI-Disciplined Priority 6L Router (v{ROUTER_VERSION})")
    ap.add_argument("--board-key", choices=["PCB1", "PCB2", "PCB3"], required=True)
    ap.add_argument("--input", "--pcb", "--target", dest="input", type=Path, required=True)
    ap.add_argument("--output", "--out", dest="output", type=Path, required=True)
    ap.add_argument("--workdir", type=Path, required=True)
    ap.add_argument("--target-manifest", "--manifest", dest="target_manifest", type=Path, required=True, help="Mandatory external target hash manifest (P0-01)")
    ap.add_argument("--fastroute-time", type=int, default=60)
    ap.add_argument("--auth-manifest", "--whitelist", dest="auth_manifest", type=Path, default=None, help="MANDATORY Ed25519-signed authorization manifest (`halo_master_authorization_v2`)")
    ap.add_argument("--trusted-baseline", dest="trusted_baseline", type=Path, default=None, help="MANDATORY Ed25519-signed trusted baseline (`halo_master_trusted_baseline_v2` v2.1.0)")
    ap.add_argument("--platform-admission", dest="platform_admission", type=Path, default=None)
    ap.add_argument("--formal-target-clearance", dest="formal_target_clearance", type=Path, default=None)
    ap.add_argument("--replay-ledger", dest="replay_ledger", type=Path, default=None)
    ap.add_argument("--replay-checkpoint", dest="replay_checkpoint", type=Path, default=None)
    ap.add_argument("--isolated-test-mode", action="store_true")
    ap.add_argument("--isolated-test-trust-root", dest="isolated_test_trust_root", type=Path, default=None)
    ap.add_argument("--isolated-test-qa-trust-root", dest="isolated_test_qa_trust_root", type=Path, default=None)
    ap.add_argument("--lib-root", type=Path, default=None)
    ap.add_argument("--mech-spec", type=Path, default=None, help="Optional 04_ME MECHANICAL_INTERFACE.json v2.0")
    ap.add_argument("--process-manifest", type=Path, default=None, help="Optional 05_SCM pcb_process_matrix_r3.json")
    ap.add_argument("--process-tier", default="R3_DEFAULT_6L_TH_STD", help="Process tier inside 05_SCM process matrix")
    ap.add_argument("--in2-mode", choices=["signal", "vbus_island", "vbus_full"], default="signal", help="JLC06081H In2.Cu (Sig3) usage mode")
    args = ap.parse_args()
    rep = run_halo_v3_sipi(
        args.board_key, args.input, args.output, args.workdir, args.fastroute_time,
        args.auth_manifest, args.lib_root, args.mech_spec, args.process_manifest, args.process_tier, args.in2_mode,
        target_manifest_path=args.target_manifest, trusted_baseline_path=args.trusted_baseline,
        replay_ledger_path=args.replay_ledger,
        isolated_test_mode=args.isolated_test_mode, isolated_test_trust_root=args.isolated_test_trust_root,
        platform_admission_path=args.platform_admission, formal_target_clearance_path=args.formal_target_clearance,
        isolated_test_qa_trust_root=args.isolated_test_qa_trust_root, replay_checkpoint_path=args.replay_checkpoint,
    )
    gv = rep["atomic_8gate_verification"]
    out_j = args.workdir / f"{args.board_key}_halo_v3_full_report.json"
    ok_wd_out, _, _ = htc.validate_auxiliary_output_path(
        out_j,
        input_paths=[args.input, args.output, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.replay_ledger, args.platform_admission, args.formal_target_clearance],
        isolated_test_mode=args.isolated_test_mode,
        purpose="sipi_router_report",
    )
    if ok_wd_out and gv.get("exit_code") != htc.EXIT_BLOCKED:
        htc.safe_write_auxiliary_file(
            out_j,
            json.dumps(rep, indent=2, ensure_ascii=False),
            input_paths=[args.input, args.output, args.target_manifest, args.auth_manifest, args.trusted_baseline, args.replay_ledger, args.platform_admission, args.formal_target_clearance],
            isolated_test_mode=args.isolated_test_mode,
            purpose="sipi_router_report",
        )
    print(json.dumps({
        "router_version": ROUTER_VERSION,
        "board": rep["board"],
        "gate_status": gv.get("status"),
        "failure_code": gv.get("failure_code"),
        "drc_before": gv.get("drc_before_err_short_warn_unconn"),
        "drc_after": gv.get("drc_after_err_short_warn_unconn"),
        "sipi_status": rep["sipi_and_blocker_audit"]["overall_sipi_status"],
        "plane_audit": rep["sipi_and_blocker_audit"]["plane_and_stackup_audit"]["status"],
        "thin_power_violations": len(rep["sipi_and_blocker_audit"]["power_integrity_audit"]["thin_power_daisy_chain_violations"]),
    }, indent=2, ensure_ascii=False))
    return int(gv.get("exit_code", 0 if gv.get("status") == "PASS" else 1))


if __name__ == "__main__":
    raise SystemExit(main())
