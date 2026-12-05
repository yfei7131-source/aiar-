#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — Native Unconnected Item Classifier
Classifies BOTH:
  1) All 385 historical IC01 unconnected items (commit 284696a2: PCB1=191, PCB2=172, PCB3=22 -> 385 exact!)
  2) All current IC01-R1 converged unconnected items (live native KiCad 9.0.9 DRC output)
into the 5 mandatory buckets:
  - POWER
  - GROUND
  - HIGH_SPEED (USB / RF / XTAL / I2S / SPI_OPT / CAM)
  - GENERAL_SIGNAL (I2C, ADC1, NTC, WET/DET, active turn-off power control, audio out, etc.)
  - MANUFACTURING_BLOCKER (cross-tagged AND explicitly counted for DSBGA-9 0.5mm escape, QFN EPAD thermal via,
    U1 south locked-copper blockade WL-PCB1-01/02, PCB3 USB-C 0.50mm rear-row above U-slot, and 0.35/0.20mm via-in-pad trade)
NO premature full auto-routing is performed.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

REPO = Path(__file__).resolve().parents[3]
MASTER = REPO / "engineering" / "master_r5_r6_r3"
ECO_EVID = MASTER / "eco_staging_candidate" / "native_verification"
OUT_DIR = MASTER / "ic01_r1_convergence"
OUT_DIR.mkdir(parents=True, exist_ok=True)

HIST_COMMIT = "284696a2eaba8f5ec571d78a3637cde177cfd4d5"

POWER_EXACT = {"VSYS", "VBUS_5V", "3V3", "1V8", "V5_POGO_L", "V5_POGO_R", "VTH_1V65"}
POWER_PREFIXES = ("VBAT_", "DRAIN_", "VCC_CMP_", "VREF_", "BAT_")
HIGH_SPEED_EXACT = {"RF_50OHM", "RF_ANT", "USB_DP", "USB_DM", "XTAL_P", "XTAL_N"}
HIGH_SPEED_PREFIXES = ("I2S_", "SPI_OPT_", "CAM_")


def extract_net_and_refs(item: Dict) -> Tuple[str, List[str], List[str]]:
    net = "UNKNOWN"
    refs = []
    descs = []
    for it in item.get("items", []):
        desc = it.get("description", "")
        descs.append(desc)
        m_net = re.search(r"\[([^\]]+)\]", desc)
        if m_net and net == "UNKNOWN":
            net = m_net.group(1)
        m_ref = re.search(r"of\s+([A-Za-z0-9_]+)\s+on", desc)
        if m_ref:
            refs.append(m_ref.group(1))
    return net, refs, descs


def primary_category(net: str) -> str:
    if net == "GND":
        return "GROUND"
    if net in POWER_EXACT or net.startswith(POWER_PREFIXES):
        return "POWER"
    if net in HIGH_SPEED_EXACT or net.startswith(HIGH_SPEED_PREFIXES):
        return "HIGH_SPEED"
    return "GENERAL_SIGNAL"


def mfg_blocker_tag(board: str, net: str, refs: List[str], descs: List[str]) -> str:
    all_txt = " | ".join(descs)
    # 1. Center thermal EPADs (U1 Pad 57, U11 Pad 17, U20 Pad 17)
    if ("Pad 57 " in all_txt and "of U1 " in all_txt) or ("Pad 17 " in all_txt and ("of U11 " in all_txt or "of U20 " in all_txt)):
        return "MFG_BLK_QFN_EPAD_THERMAL_VIA_POFV_OR_DOG_BONE"
    # 2. BQ27427 0.50mm 3x3 DSBGA-9 ball escape
    if any(r in ("U6", "U21") for r in refs):
        return "MFG_BLK_DSBGA9_0P50MM_ESCAPE_VIA_IN_PAD_TRADE"
    # 3. PCB3 0.50mm rear-row USB-C mid-mount above 9.10x4.65mm U-slot
    if board == "PCB3" and "J_USB" in refs:
        return "MFG_BLK_USBC_MIDMOUNT_0P50MM_REAR_ROW_ABOVE_USLOT"
    # 4. U1 south-edge locked-copper blockade (WL-PCB1-01 / WL-PCB1-02)
    if board == "PCB1" and "U1" in refs and net in ("USB_DP", "USB_DM", "XTAL_P", "XTAL_N", "RF_50OHM", "I2C_SDA", "I2C_SCL", "I2C1_SDA", "I2C1_SCL"):
        return "MFG_BLK_U1_SOUTH_LOCKED_COPPER_WHITELIST_WL_PCB1_01_02"
    # 5. High-density B.Cu 0.30mm-pitch ZIF FPC escape (J_FPC_R1/R2/L1)
    if any(r in ("J_FPC_R1", "J_FPC_R2", "J_FPC_L1") for r in refs):
        return "MFG_BLK_0P30MM_ZIF_FPC_FINE_PITCH_FANOUT"
    # 6. Narrow 0.8mm board power/ground plane stitch impacted by 91/267 legacy 0.35/0.20mm via-in-pad policy
    if net in ("GND", "VSYS", "VBUS_5V", "3V3"):
        return "MFG_BLK_PLANE_STITCH_0P40MM_TH_VS_PAID_POFV_TRADE"
    return "NONE_STD_6L_TH_ROUTABLE"


def classify_drc_dict(dataset_tag: str, drc_by_board: Dict[str, Dict]) -> Tuple[Dict, List[Dict]]:
    rows = []
    summary = {
        "dataset": dataset_tag,
        "total_unconnected": 0,
        "by_board": {},
        "by_primary_category": Counter(),
        "by_mfg_blocker": Counter(),
        "manufacturing_blocked_total": 0,
        "std_6l_th_directly_routable_total": 0,
        "top_nets": Counter(),
    }
    for bn in ("PCB1", "PCB2", "PCB3"):
        items = drc_by_board[bn].get("unconnected_items", [])
        b_cat = Counter()
        b_blk = Counter()
        for idx, it in enumerate(items, 1):
            net, refs, descs = extract_net_and_refs(it)
            cat = primary_category(net)
            blk = mfg_blocker_tag(bn, net, refs, descs)
            is_blk = blk != "NONE_STD_6L_TH_ROUTABLE"
            b_cat[cat] += 1
            b_blk[blk] += 1
            summary["by_primary_category"][cat] += 1
            summary["by_mfg_blocker"][blk] += 1
            summary["top_nets"][f"{bn}:{net}"] += 1
            if is_blk:
                summary["manufacturing_blocked_total"] += 1
            else:
                summary["std_6l_th_directly_routable_total"] += 1
            rows.append({
                "dataset": dataset_tag,
                "board": bn,
                "item_index": idx,
                "net": net,
                "primary_category": cat,
                "manufacturing_blocker": blk,
                "is_mfg_blocked": is_blk,
                "endpoints_refs": ";".join(refs),
                "endpoint_a": descs[0] if len(descs) > 0 else "",
                "endpoint_b": descs[1] if len(descs) > 1 else "",
            })
        summary["total_unconnected"] += len(items)
        summary["by_board"][bn] = {
            "total": len(items),
            "by_primary_category": dict(b_cat),
            "by_mfg_blocker": dict(b_blk),
            "mfg_blocked_count": sum(v for k, v in b_blk.items() if k != "NONE_STD_6L_TH_ROUTABLE"),
        }
    summary["by_primary_category"] = dict(summary["by_primary_category"])
    summary["by_mfg_blocker"] = dict(summary["by_mfg_blocker"])
    summary["top_20_nets"] = dict(summary["top_nets"].most_common(20))
    del summary["top_nets"]
    return summary, rows


def load_git_json(commit: str, rel_path: str) -> Dict:
    out = subprocess.check_output(["git", "-C", str(REPO), "show", f"{commit}:{rel_path}"])
    return json.loads(out.decode("utf-8"))


def main() -> int:
    hist_drc = {
        bn: load_git_json(HIST_COMMIT, f"engineering/master_r5_r6_r3/eco_staging_candidate/native_verification/{bn}_eco_staging_drc_parity.json")
        for bn in ("PCB1", "PCB2", "PCB3")
    }
    curr_drc = {
        bn: json.loads((ECO_EVID / f"{bn}_eco_staging_drc_parity.json").read_text(encoding="utf-8"))
        for bn in ("PCB1", "PCB2", "PCB3")
    }

    hist_sum, hist_rows = classify_drc_dict(f"HISTORICAL_284696a2_385", hist_drc)
    curr_sum, curr_rows = classify_drc_dict("IC01_R1_CURRENT", curr_drc)

    assert hist_sum["total_unconnected"] == 385, f"Expected exact 385 historical unconnected items, got {hist_sum['total_unconnected']}"

    out_json = {
        "schema_version": "1.0.0-ic01-r1",
        "governance": "CLASSIFICATION_ONLY_NO_PREMATURE_AUTOROUTING (Routing delegated to 06_EDA ONLY after SNAP-1 release + 01_QA v3 admission)",
        "historical_385_commit": HIST_COMMIT,
        "historical_385_classification": hist_sum,
        "ic01_r1_current_classification": curr_sum,
        "delta_ic01_r1_vs_historical_385": {
            "total_delta": curr_sum["total_unconnected"] - hist_sum["total_unconnected"],
            "explanation": (
                "Delta reflects real IC01-R1 hardware ECO additions (FW02-F1..F5: 4-cell ADC1 dividers, 2x Skin NTCs, "
                "I2C0/I2C1 pull-ups, PCB2/PCB3 VTH_1V65 dividers, D_WET_L/R + R_WET_INT_PU, VBUS_DET, EN_RST RC; "
                "01_QA M0-BLK-01: U1/U11/U20 center GND thermal EPADs, BQ27427 DSBGA-9, passive 2016 XTAL, IPC SC70-5/SOT-323; "
                "04_ME IC01-ECO-01: Q_REV_RR relocation out of Z3 B.Cu). All unconnected items remain unrouted by design until SNAP-1."
            ),
        },
    }
    (OUT_DIR / "UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json").write_text(json.dumps(out_json, indent=2), encoding="utf-8")

    csv_path = OUT_DIR / "UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.csv"
    all_rows = hist_rows + curr_rows
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    print(f"HISTORICAL 385 ({HIST_COMMIT[:8]}): total={hist_sum['total_unconnected']}, cats={hist_sum['by_primary_category']}, mfg_blocked={hist_sum['manufacturing_blocked_total']}")
    print(f"IC01-R1 CURRENT: total={curr_sum['total_unconnected']}, cats={curr_sum['by_primary_category']}, mfg_blocked={curr_sum['manufacturing_blocked_total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
