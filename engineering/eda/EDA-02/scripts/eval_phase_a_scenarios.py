#!/usr/bin/env python3
"""
ZYD HALO EDA-02 — T02 Phase A (6 Specialized Local Scenarios) Objective Quantitative Evaluator.

Computes exact per-scenario convergence, differential-pair skew, fine-pitch escape rate,
and congestion-pocket routing quality directly from baseline_locked + each candidate's
routed PCB & native DRC JSON (zero manual estimation).
"""
from __future__ import annotations

import json
import math
import pathlib
from collections import Counter, defaultdict
from typing import Any, Dict, List, Set, Tuple

import pcbnew

BASE = pathlib.Path(__file__).resolve().parent.parent
LOCKED = BASE / "baseline_locked"
EVID = BASE / "evidence"

FINE_PITCH_PCB1 = {"U2", "U6", "J_FPC_R1", "J_FPC_R2", "U1", "J_TAIL_1"}
FINE_PITCH_PCB2 = {"U21", "J_FPC_L1"}
POWER_NETS = {"GND", "VSYS", "VBUS_5V", "1V8", "3V3", "VREF_L", "V5_POGO_L", "SW_3V3"}
HS_RF_NETS = {"USB_DP", "USB_DM", "XTAL_P", "XTAL_N", "RF_50OHM", "RF_ANT"}
CONGESTION_BOX_PCB1 = (6.0, 0.5, 20.0, 7.5)


def parse_unconnected(drc_path: pathlib.Path) -> List[Dict[str, Any]]:
    d = json.loads(drc_path.read_text(encoding="utf-8"))
    out = []
    for u in d.get("unconnected_items", []):
        items = u.get("items", [])
        net = ""
        refs = []
        pts = []
        layers = []
        for it in items:
            desc = it.get("description", "")
            pos = it.get("pos", {})
            pts.append((float(pos.get("x", 0)), float(pos.get("y", 0))))
            if "[" in desc and "]" in desc:
                net = desc.split("[", 1)[1].split("]", 1)[0]
            if " of " in desc:
                r = desc.split(" of ", 1)[1].split(" ", 1)[0]
                refs.append(r)
            if " on " in desc:
                layers.append(desc.split(" on ", 1)[1].split(",", 1)[0].strip())
        out.append({"net": net, "refs": refs, "pts": pts, "layers": layers})
    return out


def net_track_length_mm(board: pcbnew.BOARD, net_name: str) -> float:
    return round(
        sum(
            pcbnew.ToMM(t.GetLength())
            for t in board.GetTracks()
            if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net_name
        ),
        3,
    )


def eval_board_scenarios(
    bkey: str,
    base_drc_p: pathlib.Path,
    cand_pcb_p: pathlib.Path,
    cand_drc_p: pathlib.Path,
) -> Dict[str, Any]:
    u0 = parse_unconnected(base_drc_p)
    u1 = parse_unconnected(cand_drc_p)
    fp_set = FINE_PITCH_PCB1 if bkey == "PCB1" else FINE_PITCH_PCB2

    def filter_counts(ul: List[Dict[str, Any]]) -> Dict[str, int]:
        s1_pwr = sum(1 for x in ul if x["net"] in POWER_NETS)
        s2_fp = sum(1 for x in ul if any(r in fp_set for r in x["refs"]))
        s3_cross = sum(1 for x in ul if len(set(x["layers"])) >= 2 and ("F.Cu" in x["layers"] or "B.Cu" in x["layers"]))
        s4_hs = sum(1 for x in ul if x["net"] in HS_RF_NETS)
        if bkey == "PCB1":
            x0, y0, x1, y1 = CONGESTION_BOX_PCB1
            s5_cong = sum(
                1 for x in ul
                if any(x0 <= px <= x1 and y0 <= py <= y1 for px, py in x["pts"])
            )
        else:
            s5_cong = sum(1 for x in ul if any(8.0 <= px <= 22.0 and 0.5 <= py <= 7.0 for px, py in x["pts"]))
        s6_sig = sum(1 for x in ul if x["net"] not in ("GND", "VSYS"))
        return {
            "S1_power_rails": s1_pwr,
            "S2_fine_pitch_escape": s2_fp,
            "S3_6L_cross_layer": s3_cross,
            "S4_hs_diff_rf": s4_hs,
            "S5_congestion_pocket": s5_cong,
            "S6_non_plane_signals": s6_sig,
        }

    c0 = filter_counts(u0)
    c1 = filter_counts(u1)
    scen = {}
    for k in c0:
        bval, aval = c0[k], c1[k]
        res = max(0, bval - aval)
        scen[k] = {
            "base_unconn": bval,
            "rem_unconn": aval,
            "resolved": res,
            "rate_pct": round(100.0 * res / bval, 1) if bval > 0 else None,
        }

    # Measure differential pair lengths & skew on PCB1
    hs_detail = {}
    if bkey == "PCB1" and cand_pcb_p.exists():
        b = pcbnew.LoadBoard(str(cand_pcb_p))
        for pnet, nnet in [("USB_DP", "USB_DM"), ("XTAL_P", "XTAL_N")]:
            lp = net_track_length_mm(b, pnet)
            ln = net_track_length_mm(b, nnet)
            u_rem = sum(1 for x in u1 if x["net"] in (pnet, nnet))
            hs_detail[f"{pnet}/{nnet}"] = {
                "len_p_mm": lp,
                "len_n_mm": ln,
                "skew_mm": round(abs(lp - ln), 3),
                "unconn_remaining": u_rem,
            }
        for rfn in ("RF_50OHM", "RF_ANT"):
            hs_detail[rfn] = {
                "len_mm": net_track_length_mm(b, rfn),
                "unconn_remaining": sum(1 for x in u1 if x["net"] == rfn),
            }

    return {"scenarios": scen, "hs_rf_detail": hs_detail}


def main():
    candidates = {
        "HALO_EDA_Executor_085ed463": {
            "PCB1": (BASE / "workspaces/halo_eda01_asis/PCB1/PCB1_Right_Main_r6r2_halo_out.kicad_pcb", BASE / "workspaces/halo_eda01_asis/PCB1/t03_audit/drc_cand.json"),
            "PCB2": (BASE / "workspaces/halo_eda01_asis/PCB2/PCB2_Left_Sub_30mm_r6r2_halo_out.kicad_pcb", BASE / "workspaces/halo_eda01_asis/PCB2/t03_audit/drc_cand.json"),
        },
        "Novin3dp_v2_k9shim": {
            "PCB1": (BASE / "workspaces/novin3dp_v2_k9shim/PCB1/PCB1_Right_Main_r6r2_novin_out.kicad_pcb", BASE / "workspaces/novin3dp_v2_k9shim/PCB1/t03_audit/drc_cand.json"),
            "PCB2": (BASE / "workspaces/novin3dp_v2_k9shim/PCB2/PCB2_Left_Sub_30mm_r6r2_novin_out.kicad_pcb", BASE / "workspaces/novin3dp_v2_k9shim/PCB2/t03_audit/drc_cand.json"),
        },
        "FastRoute_v0_1_16_bare": {
            "PCB1": (BASE / "workspaces/bare_fastroute_v0116/PCB1/PCB1_Right_Main_r6r2_routed.kicad_pcb", BASE / "workspaces/bare_fastroute_v0116/PCB1/t03_audit/drc_cand.json"),
            "PCB2": (BASE / "workspaces/bare_fastroute_v0116/PCB2/PCB2_Left_Sub_30mm_r6r2_routed.kicad_pcb", BASE / "workspaces/bare_fastroute_v0116/PCB2/t03_audit/drc_cand.json"),
        },
        "Freerouting_v2_6_0_bare": {
            "PCB1": (BASE / "workspaces/bare_freerouting_v260/PCB1/PCB1_Right_Main_r6r2_routed.kicad_pcb", BASE / "workspaces/bare_freerouting_v260/PCB1/t03_audit/drc_cand.json"),
            "PCB2": (BASE / "workspaces/bare_freerouting_v260/PCB2/PCB2_Left_Sub_30mm_r6r2_routed.kicad_pcb", BASE / "workspaces/bare_freerouting_v260/PCB2/t03_audit/drc_cand.json"),
        },
        "HALO_EDA_Executor_v2_Hybrid": {
            "PCB1": (BASE / "workspaces/halo_v2_hybrid/PCB1/PCB1_Right_Main_r6r2_halo_v2_out.kicad_pcb", BASE / "workspaces/halo_v2_hybrid/PCB1/t03_audit/drc_cand.json"),
            "PCB2": (BASE / "workspaces/halo_v2_hybrid/PCB2/PCB2_Left_Sub_30mm_r6r2_halo_v2_out.kicad_pcb", BASE / "workspaces/halo_v2_hybrid/PCB2/t03_audit/drc_cand.json"),
        },
    }
    base_drcs = {
        "PCB1": LOCKED / "PCB1_baseline_drc.json",
        "PCB2": LOCKED / "PCB2_baseline_drc.json",
    }

    report = {}
    for cname, bmap in candidates.items():
        report[cname] = {}
        comb = defaultdict(lambda: {"base": 0, "rem": 0})
        for bkey, (cpcb, cdrc) in bmap.items():
            if not cdrc.exists():
                report[cname][bkey] = {"status": "MISSING_OUTPUT"}
                continue
            r = eval_board_scenarios(bkey, base_drcs[bkey], cpcb, cdrc)
            report[cname][bkey] = r
            for sk, sv in r["scenarios"].items():
                comb[sk]["base"] += sv["base_unconn"]
                comb[sk]["rem"] += sv["rem_unconn"]
        report[cname]["combined"] = {
            sk: {
                "base": v["base"],
                "rem": v["rem"],
                "resolved": max(0, v["base"] - v["rem"]),
                "rate_pct": round(100.0 * max(0, v["base"] - v["rem"]) / v["base"], 1) if v["base"] else 0.0,
            }
            for sk, v in comb.items()
        }

    out_p = EVID / "t02_phase_a_6scenarios.json"
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", out_p)
    for cname, r in report.items():
        c = r.get("combined", {})
        if c:
            summary = " | ".join(f"{k[:2]}={v['resolved']}/{v['base']}({v['rate_pct']}%)" for k, v in sorted(c.items()))
            print(f"  {cname:30s}: {summary}")


if __name__ == "__main__":
    main()
