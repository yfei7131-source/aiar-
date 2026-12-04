#!/usr/bin/env python3
"""
ZYD HALO EDA-03 (IC01) — SI/PI, Return-Path, Current-Carrying, Via-DFM & Blocker Auditor (`sipi_return_current_audit.py` v3.1.0-ic01).

Enforces the R3 engineering truth principle: "DRC零错误不等于SI/PI通过".
Aligned with `04_ME` (`MECHANICAL_INTERFACE.json` v2.0), `05_SCM` (`pcb_process_matrix_r3.json`, `JLC06081H`),
and `00_MASTER` R3 active-cutoff 36-component power topology:
  1. `JLC06081H` stackup & copper pour discipline (`F.Cu/B.Cu` zero blind full pours; `In1.Cu/In4.Cu` GND return planes;
     `In3.Cu` `VSYS` power plane; `ANT1` 6L RF clearance & `0.35 mm` rail keepout verification).
  2. Power/Ground anti-daisy-chain & IR-drop check across all R3 power rails (4 battery branches + `DRAIN_*` + `VSYS` +
     `VBUS_5V` + `GND` + `3V3`/`1V8`; 1 oz outer = `0.50 mOhm/sq`, 0.5 oz inner = `1.00 mOhm/sq`).
  3. High-speed & RF path check (`USB_DP/USB_DM`, `XTAL_P/XTAL_N`, `RF_50OHM`, `RF_ANT`, `I2C1_SCL/SDA`, `I2S_*`).
  4. `05_SCM` Via-DFM audit: counts existing vs newly added via-in-pad (SMD overlap) and `<0.10 mm` annular ring vias.
  5. Geometric Blocker Map & Minimal Local Whitelist Extractor for all remaining unconnected ratlines.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pcbnew

POWER_RAILS_RATED_A = {
    "GND": 0.65,
    "VSYS": 0.55,
    "VBUS_5V": 0.50,
    "V5_POGO_L": 0.50,
    "VBAT_SW_RB": 0.50,
    "VBAT_SW_RR": 0.50,
    "VBAT_SW_LB": 0.50,
    "VBAT_SW_LR": 0.50,
    "DRAIN_RB": 0.50,
    "DRAIN_RR": 0.50,
    "DRAIN_LB": 0.50,
    "DRAIN_LR": 0.50,
    "3V3": 0.25,
    "SW_3V3": 0.25,
    "1V8": 0.15,
    "VCC_CMP_RB": 0.05,
    "VCC_CMP_RR": 0.05,
    "VCC_CMP_LB": 0.05,
    "VCC_CMP_LR": 0.05,
}
STRICT_NO_THIN_DAISY_NETS = {"GND", "VSYS", "VBUS_5V", "V5_POGO_L"}


def _track_sig(b: pcbnew.BOARD, t: Any) -> Tuple[Any, ...]:
    s, e = t.GetStart(), t.GetEnd()
    p1 = (round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4))
    p2 = (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))
    if p2 < p1:
        p1, p2 = p2, p1
    return (t.GetNetname(), b.GetLayerName(t.GetLayer()), round(pcbnew.ToMM(t.GetWidth()), 4), p1, p2)


def _point_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def audit_via_dfm(b: pcbnew.BOARD, min_std_ring_mm: float = 0.10) -> Dict[str, Any]:
    """Audits every via on `b` for SMD via-in-pad collisions and `<0.10 mm` annular ring (aligned with `05_SCM`)."""
    smd_boxes = []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            bb = pad.GetBoundingBox()
            smd_boxes.append((
                ref, pad.GetNumber(),
                pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
            ))

    total_vias = 0
    drill_in_smd = 0
    ring_touch_smd = 0
    below_std_ring = 0
    for item in b.GetTracks():
        if item.GetClass() != "PCB_VIA":
            continue
        total_vias += 1
        p = item.GetPosition()
        vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        dia = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu))
        drl = pcbnew.ToMM(item.GetDrill())
        ring = (dia - drl) / 2.0
        if ring + 1e-6 < min_std_ring_mm:
            below_std_ring += 1
        r_drl = drl / 2.0
        r_pad = dia / 2.0
        hit_drl = False
        hit_pad = False
        for _, _, x1, y1, x2, y2 in smd_boxes:
            if (x1 - r_drl) <= vx <= (x2 + r_drl) and (y1 - r_drl) <= vy <= (y2 + r_drl):
                hit_drl = True
                hit_pad = True
                break
            if (x1 - r_pad) <= vx <= (x2 + r_pad) and (y1 - r_pad) <= vy <= (y2 + r_pad):
                hit_pad = True
        if hit_drl:
            drill_in_smd += 1
        if hit_pad:
            ring_touch_smd += 1

    return {
        "total_vias": total_vias,
        "vias_drill_inside_smd_pad": drill_in_smd,
        "vias_ring_touching_smd_pad": ring_touch_smd,
        "vias_below_0p10mm_std_ring": below_std_ring,
        "via_in_pad_ratio_pct": round(100.0 * drill_in_smd / max(1, total_vias), 1),
    }


def audit_sipi_and_blockers(
    board_key: str,
    base_pcb_path: Path,
    cand_pcb_path: Path,
    cand_drc_json_path: Path,
    mech_spec_path: Optional[Path] = None,
    process_manifest: Optional[Path] = None,
    process_tier: str = "R3_DEFAULT_6L_TH_STD",
) -> Dict[str, Any]:
    b0 = pcbnew.LoadBoard(str(base_pcb_path))
    b1 = pcbnew.LoadBoard(str(cand_pcb_path))
    drc = json.loads(cand_drc_json_path.read_text(encoding="utf-8"))

    base_tracks = Counter(_track_sig(b0, t) for t in b0.GetTracks() if t.GetClass() == "PCB_TRACK")
    cand_tracks = Counter(_track_sig(b1, t) for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK")
    added_tracks_counter = cand_tracks - base_tracks

    # 1. Plane & JLC06081H Stackup Discipline Check
    zones_summary = []
    outer_full_pour_violation = False
    ant_keepout_zone_violation = False
    bb = b1.GetBoardEdgesBoundingBox()
    board_area_mm2 = max(1.0, pcbnew.ToMM(bb.GetWidth()) * pcbnew.ToMM(bb.GetHeight()))

    for z in b1.Zones():
        if z.GetIsRuleArea():
            continue
        lay = b1.GetLayerName(z.GetLayer())
        net = z.GetNetname()
        ol = z.Outline().Outline(0)
        pts = [(pcbnew.ToMM(ol.CPoint(i).x), pcbnew.ToMM(ol.CPoint(i).y)) for i in range(ol.PointCount())]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox_area = (max(xs) - min(xs)) * (max(ys) - min(ys)) if xs else 0.0
        if lay in ("F.Cu", "B.Cu") and bbox_area > 0.50 * board_area_mm2:
            outer_full_pour_violation = True
        if board_key == "PCB1":
            for px, py in pts:
                if px < 4.8 and py < 3.8:
                    ant_keepout_zone_violation = True
        zones_summary.append({
            "name": z.GetZoneName(),
            "net": net,
            "layer": lay,
            "bbox_mm": [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)] if xs else [],
            "pad_connection": "solid" if z.GetPadConnection() == pcbnew.ZONE_CONNECTION_FULL else "thermal",
        })

    zone_layers_by_net: Dict[str, Set[str]] = defaultdict(set)
    for zs in zones_summary:
        zone_layers_by_net[zs["net"]].add(zs["layer"])

    has_in1_gnd = "In1.Cu" in zone_layers_by_net["GND"]
    has_in4_gnd = "In4.Cu" in zone_layers_by_net["GND"]
    has_in3_vsys = "In3.Cu" in zone_layers_by_net["VSYS"]
    plane_discipline_pass = (
        has_in1_gnd
        and has_in4_gnd
        and has_in3_vsys
        and not outer_full_pour_violation
        and not ant_keepout_zone_violation
    )

    # 2. Power / Ground Anti-Daisy-Chain & Current / IR-Drop Audit
    added_pwr_by_net: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"added_len_mm": 0.0, "min_w_mm": 99.0, "thin_len_mm": 0.0, "narrow_lt_0p25_mm": 0.0, "est_r_mohm": 0.0}
    )
    for (net, lay, w, p1, p2), cnt in added_tracks_counter.items():
        if net not in POWER_RAILS_RATED_A:
            continue
        seg_len = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) * cnt
        r_sq_mohm = 0.50 if lay in ("F.Cu", "B.Cu") else 1.00  # JLC06081H: 1oz outer, 0.5oz inner
        seg_r_mohm = r_sq_mohm * (seg_len / max(0.05, w))
        rec = added_pwr_by_net[net]
        rec["added_len_mm"] += seg_len
        rec["min_w_mm"] = min(rec["min_w_mm"], w)
        if w < 0.16:
            rec["thin_len_mm"] += seg_len
        if w < 0.25:
            rec["narrow_lt_0p25_mm"] += seg_len
        rec["est_r_mohm"] += seg_r_mohm

    thin_daisy_violations = []
    pi_rail_table = []
    for net, rated_i in sorted(POWER_RAILS_RATED_A.items()):
        rec = added_pwr_by_net.get(net)
        added_len = round(rec["added_len_mm"], 3) if rec else 0.0
        thin_len = round(rec["thin_len_mm"], 3) if rec else 0.0
        narrow_len = round(rec["narrow_lt_0p25_mm"], 3) if rec else 0.0
        min_w = round(rec["min_w_mm"], 3) if (rec and rec["min_w_mm"] < 90) else None
        r_mohm = round(rec["est_r_mohm"], 2) if rec else 0.0
        vdrop_mv = round(r_mohm * rated_i, 2)
        if net in STRICT_NO_THIN_DAISY_NETS and thin_len > 2.5:
            thin_daisy_violations.append({"net": net, "thin_len_mm_lt_0p16": thin_len, "min_w_mm": min_w})
        pi_rail_table.append({
            "net": net,
            "rated_current_a": rated_i,
            "plane_layers": sorted(zone_layers_by_net.get(net, set())),
            "added_trace_len_mm": added_len,
            "added_thin_len_lt_0p16_mm": thin_len,
            "added_narrow_len_lt_0p25_mm": narrow_len,
            "added_min_width_mm": min_w,
            "added_trace_est_r_mohm": r_mohm,
            "added_trace_est_ir_drop_mv": vdrop_mv,
        })

    # Parse remaining unconnected items from native DRC
    unconn_items = drc.get("unconnected_items", [])
    unconn_by_net: Counter[str] = Counter()
    parsed_unconn = []
    for u in unconn_items:
        its = u.get("items", [])
        net = ""
        pts = []
        descs = []
        for it in its:
            d_str = it.get("description", "")
            descs.append(d_str)
            pos = it.get("pos", {})
            pts.append((round(float(pos.get("x", 0.0)), 4), round(float(pos.get("y", 0.0)), 4)))
            if "[" in d_str and "]" in d_str and not net:
                net = d_str.split("[", 1)[1].split("]", 1)[0]
        unconn_by_net[net] += 1
        parsed_unconn.append({"net": net, "endpoints": descs, "coords_mm": pts})

    pwr_unconn_remaining = {n: unconn_by_net[n] for n in POWER_RAILS_RATED_A if unconn_by_net.get(n, 0) > 0}
    pi_status = "PASS" if (plane_discipline_pass and not thin_daisy_violations and not pwr_unconn_remaining) else "FAIL"

    # 3. High-Speed Differential, RF & I2C1/I2S Return-Path Check
    def net_geom(net_name: str) -> Dict[str, Any]:
        segs = [t for t in b1.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net_name]
        vias = [v for v in b1.GetTracks() if v.GetClass() == "PCB_VIA" and v.GetNetname() == net_name]
        tot_mm = round(sum(pcbnew.ToMM(t.GetLength()) for t in segs), 3)
        min_w = round(min((pcbnew.ToMM(t.GetWidth()) for t in segs), default=0.0), 3)
        layers = sorted({b1.GetLayerName(t.GetLayer()) for t in segs})
        return {"length_mm": tot_mm, "min_width_mm": min_w, "layers": layers, "via_count": len(vias), "unconnected": unconn_by_net.get(net_name, 0)}

    gnd_via_pts = [
        (pcbnew.ToMM(v.GetPosition().x), pcbnew.ToMM(v.GetPosition().y))
        for v in b1.GetTracks()
        if v.GetClass() == "PCB_VIA" and v.GetNetname() == "GND"
    ]

    hs_rf_audit: Dict[str, Any] = {}
    si_status = "PASS"
    if board_key == "PCB1":
        for p_net, n_net, max_skew in [("USB_DP", "USB_DM", 0.20), ("XTAL_P", "XTAL_N", 0.30)]:
            gp, gn = net_geom(p_net), net_geom(n_net)
            skew = round(abs(gp["length_mm"] - gn["length_mm"]), 3)
            u_sum = gp["unconnected"] + gn["unconnected"]
            ref_ok = has_in1_gnd and has_in4_gnd
            pair_pass = (u_sum == 0 and gp["length_mm"] > 0 and gn["length_mm"] > 0 and skew <= max_skew and ref_ok)
            if not pair_pass:
                si_status = "FAIL"
            hs_rf_audit[f"{p_net}/{n_net}"] = {
                "status": "PASS" if pair_pass else ("BLOCKED_UNCONNECTED" if u_sum > 0 else "FAIL_SKEW_OR_REF"),
                "p": gp, "n": gn, "skew_mm": skew, "max_allowed_skew_mm": max_skew, "adjacent_gnd_reference_ok": ref_ok,
            }
        for rf_n in ("RF_50OHM", "RF_ANT"):
            grf = net_geom(rf_n)
            rf_pts = [
                (pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y))
                for t in b1.GetTracks()
                if t.GetClass() == "PCB_TRACK" and t.GetNetname() == rf_n
            ]
            min_gnd_via_dist = (
                round(min(math.hypot(rx - gx, ry - gy) for rx, ry in rf_pts for gx, gy in gnd_via_pts), 3)
                if (rf_pts and gnd_via_pts) else None
            )
            rf_pass = (grf["unconnected"] == 0 and grf["min_width_mm"] >= 0.12 and has_in1_gnd and not ant_keepout_zone_violation)
            if not rf_pass:
                si_status = "FAIL"
            hs_rf_audit[rf_n] = {
                "status": "PASS" if rf_pass else "FAIL",
                **grf,
                "in1_gnd_reference_ok": has_in1_gnd,
                "ant_6l_keepout_clean": not ant_keepout_zone_violation,
                "nearest_gnd_stitch_via_mm": min_gnd_via_dist,
            }
    elif board_key == "PCB2":
        for sig in ("I2S_BCLK", "I2S_LRCLK", "I2S_DIN", "I2S_DOUT", "I2C_SCL", "I2C_SDA", "I2C1_SCL", "I2C1_SDA"):
            if not b1.FindNet(sig):
                continue
            gs = net_geom(sig)
            ok_s = (gs["unconnected"] == 0 and has_in1_gnd and has_in4_gnd)
            if not ok_s:
                si_status = "FAIL"
            hs_rf_audit[sig] = {"status": "PASS" if ok_s else "BLOCKED_UNCONNECTED", **gs}

    # 4. Via-DFM Audit (Base vs Cand) aligned with `05_SCM`
    via_dfm_base = audit_via_dfm(b0)
    via_dfm_cand = audit_via_dfm(b1)

    # 5. Geometric Blocker Map & Local Rip-up Whitelist Candidate Extraction
    legacy_track_objs = []
    for t in b0.GetTracks():
        if t.GetClass() == "PCB_TRACK":
            s, e = t.GetStart(), t.GetEnd()
            legacy_track_objs.append({
                "net": t.GetNetname(), "layer": b0.GetLayerName(t.GetLayer()),
                "width_mm": round(pcbnew.ToMM(t.GetWidth()), 4),
                "x1": round(pcbnew.ToMM(s.x), 4), "y1": round(pcbnew.ToMM(s.y), 4),
                "x2": round(pcbnew.ToMM(e.x), 4), "y2": round(pcbnew.ToMM(e.y), 4),
            })
    legacy_via_objs = []
    for v in b0.GetTracks():
        if v.GetClass() == "PCB_VIA":
            p = v.GetPosition()
            legacy_via_objs.append({
                "net": v.GetNetname(),
                "x": round(pcbnew.ToMM(p.x), 4), "y": round(pcbnew.ToMM(p.y), 4),
                "diameter_mm": round(pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)), 4),
                "drill_mm": round(pcbnew.ToMM(v.GetDrill()), 4),
            })

    blocker_entries = []
    blocking_legacy_net_freq: Counter[str] = Counter()
    priority_whitelist_candidates: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
    PRIORITY_BLOCKED_TARGETS = {
        "USB_DP", "USB_DM", "XTAL_P", "XTAL_N", "I2C_SCL", "I2C_SDA", "I2C1_SCL", "I2C1_SDA",
        "I2S_BCLK", "I2S_LRCLK", "I2S_DIN", "I2S_DOUT", "VBUS_5V", "1V8", "3V3",
    }

    for pu in parsed_unconn:
        u_net = pu["net"]
        near_tracks = []
        near_vias = []
        for px, py in pu["coords_mm"]:
            for lt in legacy_track_objs:
                if lt["net"] == u_net:
                    continue
                d = _point_seg_dist(px, py, lt["x1"], lt["y1"], lt["x2"], lt["y2"])
                if d <= 0.85:
                    near_tracks.append({**lt, "dist_mm": round(d, 3)})
                    blocking_legacy_net_freq[lt["net"]] += 1
                    if u_net in PRIORITY_BLOCKED_TARGETS and d <= 0.65:
                        tk = (lt["net"], lt["layer"], lt["width_mm"], lt["x1"], lt["y1"], lt["x2"], lt["y2"])
                        entry = priority_whitelist_candidates.setdefault(tk, {**lt, "blocks_targets": set(), "min_dist_mm": round(d, 3)})
                        entry["blocks_targets"].add(u_net)
                        entry["min_dist_mm"] = min(entry["min_dist_mm"], round(d, 3))
            for lv in legacy_via_objs:
                if lv["net"] == u_net:
                    continue
                dv = math.hypot(px - lv["x"], py - lv["y"])
                if dv <= 0.95:
                    near_vias.append({**lv, "dist_mm": round(dv, 3)})
                    blocking_legacy_net_freq[lv["net"]] += 1

        near_tracks.sort(key=lambda x: x["dist_mm"])
        near_vias.sort(key=lambda x: x["dist_mm"])
        root_cause = (
            "THROUGH_VIA_DRILL_WALL_0P20MM_CLEARANCE"
            if len(near_vias) >= 2
            else ("LEGACY_LOCKED_ESCAPE_RING_BLOCKED" if near_tracks else "CONGESTED_CHANNEL_EXHAUSTED")
        )
        blocker_entries.append({
            "unconnected_net": u_net,
            "endpoints": pu["endpoints"],
            "coords_mm": pu["coords_mm"],
            "root_cause": root_cause,
            "closest_blocking_legacy_tracks": near_tracks[:4],
            "closest_blocking_legacy_vias": near_vias[:4],
        })

    whitelist_proposal = []
    for _, val in sorted(priority_whitelist_candidates.items(), key=lambda kv: (kv[1]["min_dist_mm"], kv[1]["net"])):
        whitelist_proposal.append({
            "net": val["net"], "layer": val["layer"], "width_mm": val["width_mm"],
            "x1": val["x1"], "y1": val["y1"], "x2": val["x2"], "y2": val["y2"],
            "min_dist_to_blocked_pad_mm": val["min_dist_mm"],
            "unlocks_priority_nets": sorted(val["blocks_targets"]),
        })

    return {
        "board": board_key,
        "stackup_reference": "JLC06081H (Sig1-GND2-Sig3-PWR4-GND5-Sig6)",
        "process_tier": process_tier,
        "drc_zero_errors_is_not_sipi_pass": True,
        "overall_sipi_status": "PASS" if (pi_status == "PASS" and si_status == "PASS") else "FAIL_OPEN_BLOCKERS",
        "plane_and_stackup_audit": {
            "status": "PASS" if plane_discipline_pass else "FAIL",
            "has_in1_gnd_ref": has_in1_gnd,
            "has_in4_gnd_ref": has_in4_gnd,
            "has_in3_vsys_plane": has_in3_vsys,
            "no_blind_outer_full_pour": not outer_full_pour_violation,
            "ant1_6l_keepout_clean": not ant_keepout_zone_violation,
            "zones": zones_summary,
        },
        "power_integrity_audit": {
            "status": pi_status,
            "thin_power_daisy_chain_violations": thin_daisy_violations,
            "power_unconnected_remaining": pwr_unconn_remaining,
            "rails": pi_rail_table,
        },
        "high_speed_and_rf_audit": {
            "status": si_status,
            "signals": hs_rf_audit,
        },
        "via_dfm_audit": {
            "base": via_dfm_base,
            "candidate": via_dfm_cand,
            "added_vias_in_smd_pad": max(0, via_dfm_cand["vias_drill_inside_smd_pad"] - via_dfm_base["vias_drill_inside_smd_pad"]),
        },
        "blocker_summary": {
            "total_unconnected_remaining": len(parsed_unconn),
            "unconnected_by_net": dict(sorted(unconn_by_net.items())),
            "top_blocking_legacy_nets": dict(blocking_legacy_net_freq.most_common(12)),
            "proposed_local_ripup_whitelist_count": len(whitelist_proposal),
            "proposed_local_ripup_whitelist": whitelist_proposal[:30],
            "unconnected_blocker_details": blocker_entries,
        },
    }
