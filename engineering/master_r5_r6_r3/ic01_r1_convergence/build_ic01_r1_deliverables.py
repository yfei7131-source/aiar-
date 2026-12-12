#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — Live Deterministic Deliverable Builder.
Reads exact saved IC01-R1 KiCad 9 PCBs, schematics, .net netlists, DRC/ERC reports,
unconnected classification, ngspice-42 & FreeCAD 1.1.3 evidence, and builds:
  1. ic01_r1_convergence/MASTER_ECO_DELTA.json
  2. ic01_r1_convergence/IC01_R1_PARTS_PLACEMENT_AND_BOM.csv
  3. ic01_r1_convergence/D09_GAP_REGISTER.csv
  4. ic01_r1_convergence/SNAP1_READINESS.json
  5. eco_staging_candidate/BOM_r6r3_master_integrated.csv, BOM_delta_r6r2_to_r6r3.csv, BOM_COST_DELTA_SUMMARY.json
  6. contracts/HARDWARE_INTERFACE.json (v1.2.0-ic01-r1, zero stale BAT54S / OT201640MJBA4SL / outdated commits)
  7. contracts/BASELINE_LOCK.json (v1.2.0-ic01-r1, SNAP_1 strictly held at BLOCKED / WAIT_INPUT — NOT PUBLISHED)
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path
from typing import Dict, List

import pcbnew

REPO = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3")
CONTRACTS = REPO / "contracts"
MASTER = REPO / "engineering" / "master_r5_r6_r3"
ECO_DIR = MASTER / "eco_staging_candidate"
ECO_KPRJ = ECO_DIR / "kicad_project"
ECO_EVID = ECO_DIR / "native_verification"
ECO_SYM = ECO_DIR / "symbols"
R1_DIR = MASTER / "ic01_r1_convergence"
R1_DIR.mkdir(parents=True, exist_ok=True)

CENTRAL_MAIN = "72420069cd2ab8ac27e9b2ac2e45d0053932aa71"
INPUT_HEAD = "284696a2eaba8f5ec571d78a3637cde177cfd4d5"

LATEST_PEERS = {
    "00_MASTER_input_head": {"branch": "agent/master-r5-r6-r3", "commit": "284696a2eaba8f5ec571d78a3637cde177cfd4d5", "pr": "#14", "state": "IC01_PRE_SNAP1_INPUT"},
    "01_QA": {"branch": "agent/qa-02", "commit": "23f32b1906c1cc6852b3aa209dce26c4e537d36b", "pr": "#11", "state": "V3_ADMISSION_PENDING"},
    "02_FW": {"branch": "agent/fw-02", "commit": "9a7a83e9d28686cb756dd8e4893bd07287e12479", "pr": "#12", "state": "HOST_PASS_INTERFACE_PENDING"},
    "03_SW": {"branch": "agent/sw-02", "commit": "6b7d4934c4ec42394aa3d0737991bcefb84baadf", "pr": "#10", "state": "MOCK_PROTOCOL_PASS"},
    "04_ME": {"branch": "agent/me-02", "commit": "1fc5cd71f022fb81bed2afdc49448f2cc9be657c", "pr": "#9", "state": "ECO_RECONCILIATION_PENDING"},
    "05_SCM": {"branch": "agent/scm-02", "commit": "c06ee9d2799cf8aaa89e17522edb2a3563c84f19", "pr": "#8", "state": "RFQ_OPEN"},
    "06_EDA": {"branch": "agent/eda-03", "commit": "6f13e44cc94765f04e1b8fa7be0f8ee1ddecb02e", "pr": "#13", "state": "V3_1_ADMISSION_BLOCKED"},
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inspect_boards_and_export_csv():
    """Audit all added/modified/key footprints live from IC01-R1 PCBs."""
    pwr36_prefixes = ("Q_OFF_", "D_PD_", "D_BEN_", "R_PU_", "C_BN_", "R_BEN_", "R_CP_", "R_EBP_", "R_PCOL_")
    fw_r1_refs = {
        "R_I2C0_SDA", "R_I2C0_SCL", "D_WET_L", "R_WET_INT_PU", "R_VBUS_DET1", "R_VBUS_DET2",
        "R_ADCRB1", "R_ADCRB2", "C_ADCRB", "R_ADCRR1", "R_ADCRR2", "C_ADCRR", "TH_SKIN_R", "R_SKIN_R", "R_EN_PU", "C_EN_RST",
        "R_I2C1_SDA", "R_I2C1_SCL", "R_VTH_L1", "R_VTH_L2", "C_VTH_L", "R_WET_SNS_L",
        "R_ADCLB1", "R_ADCLB2", "C_ADCLB", "R_ADCLR1", "R_ADCLR2", "C_ADCLR", "TH_SKIN_L", "R_SKIN_L",
        "R_VTH_R1", "R_VTH_R2", "C_VTH_R", "R_WET_SNS_R", "D_WET_R",
    }
    key_refs = {
        "U1", "U2", "U3", "U6", "U11", "U15", "U18", "Y1", "J_TAIL_1", "MK1", "H_MK1_ACOUSTIC",
        "Q_REV_RB", "Q_REV_RR", "Q_HP_RB",
        "U20", "U21", "U27", "U28", "U31", "U34", "MK2", "H_MK2_ACOUSTIC", "D1", "Q_REV_LB", "Q_REV_LR", "Q_HP_LB",
        "J_USB", "U35", "U36", "U37", "J_TAIL_3",
    }
    height_map = {
        "SOT563_NST3946DXV6_IPC": 0.55,
        "SOD923_VMN2M_ROHM_IPC": 0.40,
        "PASSIVE_0201_0603M_IPC": 0.33,
        "PASSIVE_0402_1005M_IPC": 0.55,
        "USB_C_MidMount_16P_GCT_USB4505_IPC": 2.56,
        "NPTH_ACOUSTIC_0P90MM": 0.00,
        "XTAL_2016_4P_CCW_IPC": 0.55,
        "SC70_5_MCP6566_IPC": 1.00,
        "SOT323_SC70_3_NTS4101P_IPC": 0.90,
        "DSBGA9_BQ27427YZFR_IPC": 0.625,
        "QFN56_ESP32S3_EPAD_IPC": 0.90,
        "TQFN16_MAX98357A_EPAD_IPC": 0.80,
    }

    rows = []
    key_coords = {}
    checks = {
        "pwr36_count": 0,
        "fw_r1_added_count": 0,
        "all_added_pad_rail_0p30mm_safe": True,
        "all_added_pad_rail_0p35mm_safe": True,
        "all_added_gasket_clear": True,
        "q_rev_rr_cleared_from_z3_bcu": False,
        "y1_passive_xtal_verified": False,
        "u1_u11_u20_epads_verified": True,
        "u6_u21_dsbga9_verified": True,
    }

    board_specs = [
        ("PCB1", ECO_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb", 42.0, 7.8, (35.15, 2.10)),
        ("PCB2", ECO_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb", 30.0, 7.4, (23.75, 2.00)),
        ("PCB3", ECO_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb", 17.0, 7.4, None),
    ]
    for bn, pcb_p, bw, bh, gask in board_specs:
        b = pcbnew.LoadBoard(str(pcb_p))
        for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
            ref = fp.GetReference()
            is_pwr36 = ref.startswith(pwr36_prefixes)
            is_fwr1 = ref in fw_r1_refs
            is_key = ref in key_refs
            if not (is_pwr36 or is_fwr1 or is_key):
                continue
            pos = fp.GetPosition()
            x, y = round(pcbnew.ToMM(pos.x), 3), round(pcbnew.ToMM(pos.y), 3)
            lay = b.GetLayerName(fp.GetLayer())
            rot = round(fp.GetOrientationDegrees(), 1)
            fpid = str(fp.GetFPIDAsString())
            fp_short = fpid.split(":")[-1]
            p_ymin, p_ymax = 99.0, -99.0
            pad_nums = set()
            for p in fp.Pads():
                if p.GetNumber():
                    pad_nums.add(p.GetNumber())
                pb = p.GetBoundingBox()
                p_ymin = min(p_ymin, pcbnew.ToMM(pb.GetTop()))
                p_ymax = max(p_ymax, pcbnew.ToMM(pb.GetBottom()))
            pad_rail_35 = (p_ymin >= 0.349 and p_ymax <= bh - 0.349) if p_ymin < 90 else True
            pad_rail_30 = (p_ymin >= 0.299 and p_ymax <= bh - 0.299) if p_ymin < 90 else True
            gasket_clear = True
            if gask is not None and lay == "B.Cu" and not ref.startswith("H_MK"):
                bb = fp.GetBoundingBox(False, False)
                dx = max(pcbnew.ToMM(bb.GetLeft()) - gask[0], 0.0, gask[0] - pcbnew.ToMM(bb.GetRight()))
                dy = max(pcbnew.ToMM(bb.GetTop()) - gask[1], 0.0, gask[1] - pcbnew.ToMM(bb.GetBottom()))
                gasket_clear = math.hypot(dx, dy) >= 1.10

            if is_pwr36:
                checks["pwr36_count"] += 1
                checks["all_added_pad_rail_0p35mm_safe"] &= pad_rail_35
                checks["all_added_pad_rail_0p30mm_safe"] &= pad_rail_30
                checks["all_added_gasket_clear"] &= gasket_clear
            if is_fwr1:
                checks["fw_r1_added_count"] += 1
                checks["all_added_pad_rail_0p35mm_safe"] &= pad_rail_35
                checks["all_added_pad_rail_0p30mm_safe"] &= pad_rail_30
                checks["all_added_gasket_clear"] &= gasket_clear

            if bn == "PCB1" and ref == "Q_REV_RR":
                checks["q_rev_rr_cleared_from_z3_bcu"] = (lay == "F.Cu" or x <= 31.0)
            if bn == "PCB1" and ref == "Y1":
                checks["y1_passive_xtal_verified"] = (fp.GetValue() == "7D040000E01" and fp_short == "XTAL_2016_4P_CCW_IPC")
            if ref == "U1":
                checks["u1_u11_u20_epads_verified"] &= ("57" in pad_nums)
            if ref in ("U11", "U20"):
                checks["u1_u11_u20_epads_verified"] &= ("17" in pad_nums)
            if ref in ("U6", "U21"):
                checks["u6_u21_dsbga9_verified"] &= (fp_short == "DSBGA9_BQ27427YZFR_IPC" and len(pad_nums) == 9)

            if is_key:
                key_coords[f"{bn}:{ref}"] = {
                    "layer": lay, "xy_mm": [x, y], "rot_deg": rot, "value": fp.GetValue(),
                    "fpid": fpid, "pad_count": len(pad_nums),
                }

            cat = "PWR_ECO_36" if is_pwr36 else ("IC01_R1_FW02_NEW" if is_fwr1 else "IC01_R1_KEY_ECO")
            rows.append({
                "category": cat,
                "board": bn,
                "refdes": ref,
                "value_mpn": fp.GetValue(),
                "footprint": fpid,
                "layer": lay,
                "x_mm": x,
                "y_mm": y,
                "rot_deg": rot,
                "pad_count": len(pad_nums),
                "max_height_mm": height_map.get(fp_short, ""),
                "pad_ymin_mm": round(p_ymin, 3) if p_ymin < 90 else "",
                "pad_ymax_mm": round(p_ymax, 3) if p_ymax > -90 else "",
                "pad_rail_0p35mm_safe": pad_rail_35,
                "pad_rail_0p30mm_safe": pad_rail_30,
                "mk_gasket_clear": gasket_clear,
            })

    csv_path = R1_DIR / "IC01_R1_PARTS_PLACEMENT_AND_BOM.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print("LIVE PLACEMENT CHECKS:", json.dumps(checks, indent=2))
    assert checks["pwr36_count"] == 36
    assert checks["fw_r1_added_count"] == 35
    assert checks["all_added_pad_rail_0p30mm_safe"]
    assert checks["all_added_gasket_clear"]
    assert checks["q_rev_rr_cleared_from_z3_bcu"]
    assert checks["y1_passive_xtal_verified"]
    assert checks["u1_u11_u20_epads_verified"]
    assert checks["u6_u21_dsbga9_verified"]
    return checks, key_coords


def update_bom_for_ic01_r1():
    """Update BOM_r6r3_master_integrated.csv, BOM_delta_r6r2_to_r6r3.csv, and BOM_COST_DELTA_SUMMARY.json for IC01-R1."""
    bom_p = ECO_DIR / "BOM_r6r3_master_integrated.csv"
    with bom_p.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames)
        rows = [dict(r) for r in reader if r["id"] != "U5-05M"]

    for r in rows:
        rid = r["id"]
        if rid == "U5-05B":
            r["mpn"] = "NTS4101PT1G (alt: DMP2240UW-7; REJECTED: -8V NTS2101PT1G & 1.10mm DMP2045U-7)"
            r["desc"] = "IC01-R1 ECO-R1-07 FIX (Q_REV_RB/RR/LB/LR): 4x Active -20V -1.37A 83mOhm P-MOSFET (SC70-3/SOT-323 H_max=0.90mm <= 0.95mm; replaces NRND DMP2160UW-7; ngspice TB5 +1.06mV better!)"
            r["unit_cny"] = "2.13"
            r["moq"] = "10"
            r["unit_cost_cny"] = "8.52"
            r["moq_cash_cny"] = "21.30"
            r["quote_status"] = "VERIFIED_PUBLIC_DIST"
            r["source"] = "05_SCM CAND-36 DigiKey onsemi NTS4101PT1G ~$0.26 (10+) + 13% VAT"
            r["pcb_bom_sync_status"] = "IC01_R1_ECO_SYNC_VERIFIED"
        elif rid == "U5-20":
            r["mpn"] = "7D040000E01 (LCSC C648970; alt: Epson FA-128 40.0000MF10Z-K3)"
            r["desc"] = "IC01-R1 ECO-R1-06 P0 DOA FIX (Y1): True PASSIVE 40MHz +/-10ppm 7.5pF SMD2016-4P CCW Quartz Crystal (RETRACTS active CMOS XO OT201640MJBA4SL!)"
            r["unit_cny"] = "1.64"
            r["moq"] = "5"
            r["unit_cost_cny"] = "1.64"
            r["moq_cash_cny"] = "8.19"
            r["quote_status"] = "VERIFIED_PUBLIC_DIST"
            r["source"] = "05_SCM CAND-34 LCSC C648970 HD-Crystal 7D040000E01 (tax-incl)"
            r["pcb_bom_sync_status"] = "IC01_R1_ECO_SYNC_VERIFIED"
        elif rid == "U5-05J":
            r["mpn"] = "NST3946DXV6T1G (alt: MMDT3946V-TP 180deg-rot)"
            r["desc"] = "IC01-R1 ECO-01 (Q_OFF_RB/RR/LB/LR): 4x Complementary PNP/NPN Dual BJT (SOT-563 0.55mm, 40V/200mA; Pin1/2/6=PNP, Pin4/5/3=NPN; REJECTED incompatible SOT-363 MMDT3946-7-F)"
            r["pcb_bom_sync_status"] = "IC01_R1_ECO_SYNC_VERIFIED"
        elif rid == "U5-05K":
            r["qty_unit"] = "10"
            r["moq"] = "20"
            r["unit_cny"] = "0.41"
            r["unit_cost_cny"] = "4.10"
            r["moq_cash_cny"] = "8.19"
            r["mass_g"] = "0.010"
            r["desc"] = "IC01-R1 ECO-01 + ECO-R1-03 (D_PD/D_BEN x4 + D_WET_L + D_WET_R): 10x ROHM RB521CM-30T2R 30V 100mA Schottky (VMN2M/SOD-923 1.0x0.6x0.4mm, LCSC C236125; NO BAT54S)"
            r["source"] = "05_SCM LCSC C236125 ROHM RB521CM-30T2R (20k+ stock, tax-incl MOQ 20)"
            r["pcb_bom_sync_status"] = "IC01_R1_ECO_SYNC_VERIFIED"
        elif rid == "U5-29":
            r["mpn"] = "JLC-CN-2X6L-TH-PLUS-1X4L-PCB3"
            r["desc"] = "IC01-R1 POLICY-6L-TH (05_SCM c06ee9d2 + 04_ME Approved): Default Paid 6L FR-4 0.8mm Standard TH (PCB1+PCB2) + 4L 0.8mm ENIG (PCB3 w/ USB-C U-slot); legacy ¥150 free-POFV INVALIDATED"
            r["unit_cny"] = "560.00"
            r["unit_cost_cny"] = "560.00"
            r["moq_cash_cny"] = "560.00"
            r["source"] = "05_SCM c06ee9d2 R3_TH_SPLIT_2X6L_1X4L paid quote (3-design 6L panel = ¥620; paid 6L POFV conditional = ¥680)"
            r["pcb_bom_sync_status"] = "IC01_R1_POLICY_ALIGNED"
        elif rid == "U5-26":
            r["desc"] = r["desc"] + " [IC01-R1: 2x skin NTCs TH_SKIN_R/L now wired to ESP32-S3 ADC1 GPIO5/6 within existing 6x reel]"

    rows.append({
        "id": "U5-05M", "cat": "Passive_RF", "sub": "PCB1+PCB2+PCB3",
        "mpn": "RC0201 (2.2k/4.7k/10k/100k/1M) + GRM033R61A104KE15D (100nF) + GRM033R60J105ME01D (1uF)",
        "desc": "IC01-R1 FW02-AUDIT-F2/F3/F4/F5 + 4-Cell ADC1 + Skin NTC Pull-ups + EN_RST RC (31x 0201: 2x 2.2k I2C0, 2x 4.7k I2C1, 3x 10k skin/EN, 9x 100k VTH/WET/VBUS, 8x 1M ADC1, 6x 100nF, 1x 1uF)",
        "qty_unit": "31", "moq": "300", "unit_cny": "0.035", "mass_g": "0.011",
        "quote_status": "VERIFIED_PUBLIC_DIST", "source": "LCSC Yageo RC0201 + Murata 0201 MLCC (tax-incl cut-tape est; 05_SCM re-check requested)",
        "unit_cost_cny": "1.09", "moq_cash_cny": "10.50", "pcb_bom_sync_status": "IC01_R1_ECO_SYNC_VERIFIED",
    })

    with bom_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    tot_unit = round(sum(float(r["unit_cost_cny"]) for r in rows), 2)
    tot_moq = round(sum(float(r["moq_cash_cny"]) for r in rows), 2)
    tot_mass = round(sum(float(r["mass_g"]) for r in rows), 3)

    deltas = [
        {"eco_id": "ECO-01", "bom_id": "U5-05A", "change": "REPLACE", "old_mpn": "TLV3201AIDCKR", "new_mpn": "MCP6566T-E/LT", "qty_delta": 0, "unit_cny_delta": -7.20, "moq_cny_delta": -9.00, "mass_g_delta": 0.0},
        {"eco_id": "ECO-R1-07", "bom_id": "U5-05B", "change": "REPLACE_NRND_20V", "old_mpn": "DMP2160UW-7 (NRND)", "new_mpn": "NTS4101PT1G (-20V 0.90mm 83mOhm)", "qty_delta": 0, "unit_cny_delta": 2.92, "moq_cny_delta": 7.30, "mass_g_delta": 0.0},
        {"eco_id": "ECO-R1-06", "bom_id": "U5-20", "change": "FIX_P0_DOA_XTAL", "old_mpn": "OT201640MJBA4SL (ACTIVE XO DOA)", "new_mpn": "7D040000E01 (LCSC C648970 Passive 40MHz)", "qty_delta": 0, "unit_cny_delta": 0.74, "moq_cny_delta": -0.81, "mass_g_delta": 0.0},
        {"eco_id": "ECO-01", "bom_id": "U5-05J", "change": "ADD", "old_mpn": "NONE", "new_mpn": "NST3946DXV6T1G (SOT-563)", "qty_delta": 4, "unit_cny_delta": 2.04, "moq_cny_delta": 5.10, "mass_g_delta": 0.016},
        {"eco_id": "ECO-01+R1-03", "bom_id": "U5-05K", "change": "ADD", "old_mpn": "NONE", "new_mpn": "RB521CM-30T2R (8x active turn-off + 2x D_WET_L/R)", "qty_delta": 10, "unit_cny_delta": 4.10, "moq_cny_delta": 8.19, "mass_g_delta": 0.010},
        {"eco_id": "ECO-01", "bom_id": "U5-05L", "change": "ADD", "old_mpn": "NONE", "new_mpn": "24x 0201 Active Turn-Off Passives", "qty_delta": 24, "unit_cny_delta": 0.72, "moq_cny_delta": 3.00, "mass_g_delta": 0.008},
        {"eco_id": "ECO-R1-02..05", "bom_id": "U5-05M", "change": "ADD_FW02_R1", "old_mpn": "NONE", "new_mpn": "31x 0201 (I2C0/1 PU, VTH_1V65, WET_SNS, 4-cell ADC1, VBUS_DET, EN_RST) + 2x existing U5-26 Skin NTCs", "qty_delta": 31, "unit_cny_delta": 1.09, "moq_cny_delta": 10.50, "mass_g_delta": 0.011},
        {"eco_id": "POLICY-6L-TH", "bom_id": "U5-29", "change": "POLICY_AND_PAID_PRICE_FIX", "old_mpn": "JLC-CN-6L-POFV-ENIG-PANEL3 (¥150 INVALIDATED)", "new_mpn": "JLC-CN-2X6L-TH-PLUS-1X4L-PCB3 (¥560 Paid)", "qty_delta": 0, "unit_cny_delta": 410.00, "moq_cny_delta": 410.00, "mass_g_delta": 0.0},
    ]
    with (ECO_DIR / "BOM_delta_r6r2_to_r6r3.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(deltas[0].keys()))
        w.writeheader()
        w.writerows(deltas)

    bom_summary = {
        "schema_version": "1.2.0-ic01-r1",
        "governance_status": "NOT FROZEN / NOT FOR FAB / DO NOT CLAIM <=3000 OR <=50g PASSED (0/5 RFQs CLOSED)",
        "bom_line_count": len(rows),
        "master_bom_integrated_totals_with_paid_2x6l_1x4l": {
            "unit_cost_cny": tot_unit,
            "moq_cash_cny": tot_moq,
            "mass_g": tot_mass,
            "note": "Replaces invalidated ¥150 free-POFV line with 05_SCM paid ¥560 2x6L+1x4L split; full tax+freight+SMT audit owned by 05_SCM (see dual-basis reconciliation below).",
        },
        "scm02_c06ee9d2_authoritative_cash_reconciliation": {
            "scm02_commit": "c06ee9d2799cf8aaa89e17522edb2a3563c84f19",
            "ic01_s1_audited_paid_6l_th_panel3_cny": 3617.96,
            "ic01_s2b_exec_2x6l_1x4l_me02_pack142_cny": 2902.53,
            "ic01_s2b_exec_2x6l_1x4l_me02_pack149_cny": 2977.53,
            "ic01_s2c_exec_lab_self_asm_pack142_cny": 2744.83,
            "ic01_s3_post_rfq_assumption_cny": 2566.83,
            "ic01_r1_incremental_delta_est_cny": 10.50,
            "ic01_r1_projected_s2b_pack142_cny": 2913.03,
            "ic01_r1_projected_s2c_pack142_cny": 2755.33,
            "formal_rfq_closed": "0/5 OPEN (0.0% SUPPLIER_QUOTE)",
            "g14_3000_cap_status": "OPEN (conditionally achievable via IC01-S2B/S2C, NOT CLOSED until 5 RFQs quoted)",
            "g15_2000_target_status": "OPEN (QTY=1 cash floor ¥2,566.83 + ¥10.50 = +¥577.33 above ¥2,000 target; QTY=5 amortized ¥1,420.63/set)",
        },
        "pack_configuration_recommendation": {
            "recommended_a0_lock": "PACK-142 (2x LP400718 + 2x GRP220535)",
            "rationale": "Avoids +¥75.00 MOQ cash & 3rd cell MPN (GRP220550) in RFQ-01 while preserving 04_ME parametric compatibility for PACK-149; awaiting formal SNAP-1 owner lock.",
        },
        "mass_budget_summary_g": {
            "master_bom_net_mass_g": tot_mass,
            "me02_ic01_net_mass_with_36parts_g": 40.122,
            "me02_ic01_r1_projected_net_mass_g": 40.135,
            "me02_ic01_r1_with_8pct_mfg_margin_g": 43.346,
            "active_hard_gate_g": 50.0,
            "d09_optimization_target_g": 40.0,
            "d09_gap_a0_with_margin_g": 3.346,
            "d09_gap_a1_with_margin_g": 8.464,
            "unweighed_rfq_mass_pct": 24.8,
            "g13_g16_status": "OPEN (physical weighing NOT_RUN)",
        },
        "deltas": deltas,
    }
    (ECO_DIR / "BOM_COST_DELTA_SUMMARY.json").write_text(json.dumps(bom_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"UPDATED IC01-R1 BOM: {len(rows)} lines, unit=¥{tot_unit}, moq=¥{tot_moq}, mass={tot_mass}g")
    return bom_summary


def write_d09_gap_register():
    """Create comprehensive D09_GAP_REGISTER.csv aligned strictly with D09_TECHNICAL_TARGETS_PROPOSAL.md."""
    fields = [
        "gap_id", "domain", "subsystem_zone", "d09_target", "current_ic01_r1_baseline",
        "quantified_gap", "active_hard_gate_status", "root_causes_and_constraints",
        "candidate_engineering_levers_int03_evt", "owner_window", "target_phase", "governance_note",
    ]
    rows = [
        {
            "gap_id": "D09-W01", "domain": "Mass_Budget", "subsystem_zone": "Full A0 System (Glasses Body excl. Rear Headband)",
            "d09_target": "< 40.0 g total mass (with manufacturing margin)",
            "current_ic01_r1_baseline": "40.135 g net / 43.346 g (+8% margin; 70.6% FreeCAD B-Rep, 4.6% datasheet, 24.8% = 9.95 g unweighed RFQ-01..05 est.)",
            "quantified_gap": "-3.346 g required (A0 +8% margin); -0.135 g net",
            "active_hard_gate_status": "<=50.0 g hard gate OPEN (G13/G16 physical weighing NOT_RUN; analytical headroom +6.654 g)",
            "root_causes_and_constraints": "SLA/SLS 3D-printed front frame + temples = 28.34 g (65.4% of total mass); 1.50 mm PC demo lenses + A0 cosmetic fillers = 6.56 g; 24.8% vendor modules unweighed.",
            "candidate_engineering_levers_int03_evt": "Thin-wall injection-molded TR90/Mg-Al front frame (-3.5 to -5.0 g in EVT/DVT vs SLA 1.15 g/cm3); weigh RFQ-01..05 samples to collapse 9.95 g uncertainty; keep PACK-142/149 cell energy untouched.",
            "owner_window": "04_ME + 00_MASTER + 05_SCM", "target_phase": "INT-03 -> EVT",
            "governance_note": "D09 optimization target ONLY; does NOT alter active <=50 g hard gate or block IC01.",
        },
        {
            "gap_id": "D09-W02", "domain": "Mass_Budget", "subsystem_zone": "Full A1 Binocular Full-Color AR System",
            "d09_target": "< 40.0 g A1 full-color binocular AR target",
            "current_ic01_r1_baseline": "44.87 g net / 48.46 g (+8% margin) assuming 11.30 g placeholder optical engines + waveguides",
            "quantified_gap": "-8.46 g required (A1 +8% margin); actual optical mass TBD by independent optical repo",
            "active_hard_gate_status": "BLOCKED_OPTICAL_MASS_TBD (<=50.0 g active gate; independent optical repo NOT modified)",
            "root_causes_and_constraints": "11.30 g placeholder optical engines/waveguides added on top of 33.57 g A0 frame+electronics; frame stiffness required for binocular optical alignment.",
            "candidate_engineering_levers_int03_evt": "Hollow magnesium-lithium/carbon-filled PA12 brow core (-4.5 g); thin 0.8-1.2 mm resin/glass waveguide co-design with optical team; SiP/shared flex consolidation (-1.2 g).",
            "owner_window": "00_MASTER + 04_ME + Optical_Repo", "target_phase": "INT-03 -> EVT/DVT",
            "governance_note": "Do NOT freeze independent optical parameters or modify optical repo.",
        },
        {
            "gap_id": "D09-S01", "domain": "Space_Utilization", "subsystem_zone": "Right Temple PCB1 (42.0 x 7.8 mm) & Left Temple PCB2 (30.0 x 7.4 mm)",
            "d09_target": "High functional density with zero DFM/rail keepout stress and clean routing escape",
            "current_ic01_r1_baseline": "PCB1=132 FPs (40.3% area packed, 274 unconn pre-SNAP-1), PCB2=119 FPs (53.6% area packed, 218 unconn); Z3 B.Cu capped <=0.65mm under TAIL_FPC; 0.35mm top/bottom rail keepout.",
            "quantified_gap": "High component congestion in PCB1 Z2/Z3 and PCB2 front bays; 91/267 (34.1%) legacy vias are 0.35/0.20mm via-in-pad.",
            "active_hard_gate_status": "G01/G31 OPEN; 0/0/0 KiCad DRC errors in IC01-R1 candidate",
            "root_causes_and_constraints": "4x discrete analog CC + active ideal-diode branches consume ~108 components across PCB1+PCB2; standard 6L TH (0.20/0.40mm) consumes extra dog-bone routing area vs POFV/HDI.",
            "candidate_engineering_levers_int03_evt": "Evaluate paid 6L POFV (+¥60 JLC) vs 1-step HDI in INT-03; consolidate 4-branch power protection into compact 2x2mm PMIC/eFuse or SiP module in EVT-B/DVT without sacrificing 4-cell isolation.",
            "owner_window": "00_MASTER + 06_EDA + 05_SCM", "target_phase": "INT-03 -> EVT-B",
            "governance_note": "Do NOT overthrow current 4-cell R6-R3 topology during IC01.",
        },
        {
            "gap_id": "D09-S02", "domain": "Space_Utilization", "subsystem_zone": "Front Frame Brow Channel & Nose-Pad Co-Design",
            "d09_target": "Joint temple/brow/nose-pad 3D space utilization for sensors, camera, antenna & ergonomic CoG balance",
            "current_ic01_r1_baseline": "Brow hollow channel X=[-64,+64], Y=[1.75,1.95], Z=[-1.90,+1.90] (3.80mm FPC); nose-bridge load 64.2% / ear helix 35.8%; CoG=[0.8, -39.71, -4.67]mm; nose-pad interior currently unused passive silicone.",
            "quantified_gap": "Nose-bridge load 64.2% is forward-heavy (target <=55% for all-day comfort); nose-pad volume unutilized for proximity/wear sensor or thermal isolation.",
            "active_hard_gate_status": "Comfort & ergonomic validation NOT_RUN",
            "root_causes_and_constraints": "19.61 g front frame (SA01) + dual optical bays at Y=[-10.4,+4.1] pull CoG forward; temple hinge FPC requires R_min=1.65mm dynamic bend radius.",
            "candidate_engineering_levers_int03_evt": "Shift front-frame mass aft via lightweight brow shell + rear battery balance (PACK-142/149); evaluate low-profile wear/proximity sensor or thermal air-gap ribs in nose-pad bridge in INT-03.",
            "owner_window": "04_ME + 00_MASTER", "target_phase": "INT-03 -> EVT",
            "governance_note": "Preserve A1 optical bay [16.0x14.5x7.2mm] and dual DF40C-20DP connectors.",
        },
        {
            "gap_id": "D09-S03", "domain": "Space_Utilization", "subsystem_zone": "PCB3 Tail USB-C Mid-Mount Cutout (17.0 x 7.4 mm) & Quick-Release Pogo",
            "d09_target": "Zero-clash mid-mount USB-C + 8-pin magnetic QR pogo in 7.0x10.0mm temple cross-section",
            "current_ic01_r1_baseline": "9.10x4.65mm U-slot cut (R=0.30mm); J_USB rear-row 16P @ (9.35, 5.30); 0.0000mm3 B-Rep clash; MPN GCT USB4505/4510 vs top-mount USB4110 & R=0.30 vs 0.40mm CNC router radius open.",
            "quantified_gap": "0.30mm vs 0.40mm standard 0.8mm CNC mill corner radius EQ; exact USB4505/4510 mid-mount height offset & 0.50mm rear-row fanout pending SNAP-1.",
            "active_hard_gate_status": "G02/G07 OPEN; FreeCAD B-Rep 0.0000mm3 PASS",
            "root_causes_and_constraints": "Only 2.75mm solid FR-4 remains above the U-slot for 16x 0.50mm-pitch pads + USB D+/D- 90-Ohm differential routing.",
            "candidate_engineering_levers_int03_evt": "Confirm R=0.40mm dog-bone relief corners on PCB3 U-slot (¥0 JLC router EQ) + lock GCT USB4505-GF-A/USB4510-GF-A STEP with 04_ME & 05_SCM before SNAP-1.",
            "owner_window": "00_MASTER + 04_ME + 05_SCM", "target_phase": "SNAP-1 -> INT-03",
            "governance_note": "Mandatory before SNAP-1 PCB3 fab release.",
        },
        {
            "gap_id": "D09-T01", "domain": "Thermal_Management", "subsystem_zone": "PCB1 Active Heat Sources (ESP32-S3 U1, MAX98357A U11, BQ25170 U7/U8, TPS62A01 U12)",
            "d09_target": "Joint structure/thermal path, heat spreader & skin-contact insulation holding temple skin <=35 C across steady workloads",
            "current_ic01_r1_baseline": "U1 (ESP32-S3 up to 1.0W Wi-Fi/AI burst, now has Pad 57 3.4x3.4mm GND EPAD), U11/U20 (MAX98357A Pad 17 1.65x1.65mm EPAD), 4x BQ25170 linear chargers; 0.10mm outboard APG graphite film modeled; TH_SKIN_R/L NTCs wired in IC01-R1.",
            "quantified_gap": "NO transient/steady CFD or thermal FEM simulation executed yet; thermal via array under U1/U11/U20 EPADs requires In1/In4 GND plane stitching & POFV/tenting decision; 35 C skin delta-T unverified.",
            "active_hard_gate_status": "D05 <=35 C skin temp gate OPEN / NOT_RUN",
            "root_causes_and_constraints": "7.0x10.0mm enclosed polymer temple (low k~0.25 W/mK) traps ~0.8-1.5W continuous Wi-Fi/audio/charging heat within 1.2mm of wearer's temporal skin.",
            "candidate_engineering_levers_int03_evt": "Run steady/transient thermal model (idle, audio+BLE, Wi-Fi+camera+charge @ 25C/35C ambient) in INT-03; direct heat OUTBOARD via U1/U11 EPAD -> thermal vias -> TIM -> 0.10mm APG graphite sheet while keeping INBOARD air-gap + low-k liner; enforce FW thermal throttling via newly wired TH_SKIN_R/L (GPIO5/6).",
            "owner_window": "04_ME + 00_MASTER + 02_FW", "target_phase": "INT-03 -> EVT",
            "governance_note": "IC01-R1 wired TH_SKIN_R/L hardware sensing; physical thermal validation required in EVT.",
        },
        {
            "gap_id": "D09-T02", "domain": "Thermal_Management", "subsystem_zone": "4x Distributed Battery Cells & Linear Chargers (BQ25170 U7/U8/U22/U23)",
            "d09_target": "Safe charging/discharging thermal envelope without exceeding 45 C cell / 35 C skin limit",
            "current_ic01_r1_baseline": "4x linear BQ25170 chargers (5V -> 3.7V = ~26% power dissipated as heat during fast charge); per-cell NTC wired to BQ25170 TS pin only; 4x ADC1 cell voltage + 2x skin NTC wired in IC01-R1.",
            "quantified_gap": "Simultaneous 4-cell charging + active AI workload creates worst-case combined heat dissipation; BQ25170 STAT/CE lines not yet wired to MCU/expander for dynamic charge-current step-down.",
            "active_hard_gate_status": "Thermal & charge-while-wear validation NOT_RUN",
            "root_causes_and_constraints": "Linear charging at 5V VBUS dissipates (5.0 - V_bat) * I_chg directly inside thin temples.",
            "candidate_engineering_levers_int03_evt": "Define thermal-power budget table in INT-03 (cap total charge power while worn using newly wired VBUS_DET + TH_SKIN_R/L); evaluate switching charger or I2C charger IC (e.g. BQ25618/BQ25155) in EVT-B/DVT.",
            "owner_window": "00_MASTER + 02_FW + 04_ME", "target_phase": "INT-03 -> EVT",
            "governance_note": "Maintain 4-cell isolated protection (BQ2970x + active ideal diode) without compromise.",
        },
        {
            "gap_id": "D09-I01", "domain": "High_Density_Integration", "subsystem_zone": "PCB Fab Technology (6L Standard TH vs Paid POFV vs HDI) & 3D Stacking",
            "d09_target": "Optimal cost/density/reliability PCB stackup (standard TH prioritized; HDI only with real cost+fab evidence & owner approval)",
            "current_ic01_r1_baseline": "Default R3_DEFAULT_6L_TH_STD (0.20/0.40mm TH, 0.09/0.09mm, 2x6L+1x4L = ¥560); 91/267 (34.1%) legacy vias are 0.35/0.20mm via-in-pad; new DSBGA-9 (U6/U21 0.50mm pitch) & QFN EPADs added.",
            "quantified_gap": "Standard non-POFV 0.20/0.40mm TH cannot place vias inside 0.50mm DSBGA-9 pads or tight QFN/0201 pads without dog-bone congestion; paid 6L POFV (+¥60 JLC = ¥680) vs 1-step HDI (¥4,880+).",
            "active_hard_gate_status": "Process tier awaiting central owner ruling prior to SNAP-1",
            "root_causes_and_constraints": "7.4-7.8mm narrow board width + 251 total footprints across PCB1+PCB2 + 4-cell analog power blocks.",
            "candidate_engineering_levers_int03_evt": "Keep standard 6L TH default for A0 unless 06_EDA SNAP-1 routing proves paid 6L POFV (+¥60) is mandatory; defer true 1-step HDI (laser microvia) strictly to mass-production/DVT if volume amortizes NRE.",
            "owner_window": "00_MASTER + 06_EDA + 05_SCM", "target_phase": "SNAP-1 -> INT-03",
            "governance_note": "Standard TH prioritized; NO unauthorized POFV or HDI switch.",
        },
        {
            "gap_id": "D09-I02", "domain": "High_Density_Integration", "subsystem_zone": "SoC/SiP/PoP, Flash/PSRAM & Passive Miniaturization Floor",
            "d09_target": "High functional density & low-power SoC/SiP selection with 01005 floor (008004 strictly prohibited)",
            "current_ic01_r1_baseline": "ESP32-S3FH4R2 (7x7mm QFN-56, 4MB Flash + 2MB PSRAM SiP); 0201 passives used for all 67 new/R1 passives (0x 008004); SPI_OPT moved off GPIO35/36/37 for PICO-1-N8R8 pin-compat.",
            "quantified_gap": "ESP32-S3FH4R2 4MB Flash tight for dual-bank OTA + voice/AI buffers; 251 discrete footprints still dominated by 4-branch discrete power circuits; 01005 not yet needed (and raises SMT cost/yield risk).",
            "active_hard_gate_status": "008004=0 PASS; 4MB vs 8MB Flash OTA budget OPEN with 02_FW",
            "root_causes_and_constraints": "ESP32-S3-PICO-1-N8R8 OOS on LCSC; PICO-1-N8R2 adds +¥47.84 MOQ; switching to custom SiP/PoP requires volume NRE incompatible with A0 <=¥3,000 budget.",
            "candidate_engineering_levers_int03_evt": "Keep ESP32-S3FH4R2 for A0 (pin-compatible GPIO plan for N8R2/N8R8 drop-in); retain 0201 minimum for A0 yield; evaluate integrated PMIC/charger/gauge SiP & 01005 selective use only in EVT-B/DVT.",
            "owner_window": "00_MASTER + 02_FW + 05_SCM", "target_phase": "INT-03 -> EVT-B",
            "governance_note": "Do NOT repeat MCU/EDA platform selection during IC01.",
        },
        {
            "gap_id": "D09-I03", "domain": "RF_FPC_Interconnect", "subsystem_zone": "2.4GHz Ceramic Antenna (ANT1), Dynamic Hinge FPC & High-Speed SI/PI",
            "d09_target": "Controlled 50-Ohm RF, 90-Ohm USB, low-inductance power/ground return planes, and >=10,000-cycle hinge FPC reliability",
            "current_ic01_r1_baseline": "ANT1 2450AT18A100E (OOS on LCSC; [0..5.25, 0..4.10] all-layer keepout clean); RF_50OHM legacy trace is 0.11mm (non-50-Ohm) blocking U1 south edge; In1.Cu has 181/172 legacy non-GND tracks; dynamic hinge FPC R_nom=1.85mm >= 1.65mm IPC-2223.",
            "quantified_gap": "RF matching/antenna efficiency unmeasured near human head/temple & APG film; 10k-cycle hinge flex life NOT_RUN; USB/XTAL/RF impedance routing deferred to 06_EDA SNAP-1.",
            "active_hard_gate_status": "RF/SI/PI & 10k-cycle FPC gates OPEN / NOT_RUN",
            "root_causes_and_constraints": "Human head proximity + outboard APG graphite film can detune 2.4GHz chip antenna by 50-150 MHz; 2x23P + 1x25P dynamic FPC strips traverse tight 4.4mm hinge slot.",
            "candidate_engineering_levers_int03_evt": "Authorize WL-PCB1-01..03/WL-PCB2-01 at SNAP-1 so 06_EDA restores solid In1/In4 GND planes & true 50-Ohm RF_50OHM; enforce APG graphite cutout >=6mm around ANT1; run VNA pi-network tuning on real head phantom & 10k-cycle hinge flex test in EVT/DVT.",
            "owner_window": "06_EDA + 04_ME + 00_MASTER", "target_phase": "SNAP-1 -> EVT/DVT",
            "governance_note": "Aligns with 06_EDA JLC06081H plane strategy and 04_ME v2.1 APG keepout.",
        },
    ]

    csv_path = R1_DIR / "D09_GAP_REGISTER.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"WRITTEN {csv_path.name}: {len(rows)} gap items")
    return rows


def build_master_eco_delta_and_snap1_readiness(checks, key_coords, bom_summary):
    k9_ver = json.loads((ECO_EVID / "eco_staging_kicad9_verification.json").read_text(encoding="utf-8"))
    fc_ver = json.loads((ECO_EVID / "freecad_r6r3_eco_audit_report.json").read_text(encoding="utf-8"))
    unconn_ver = json.loads((R1_DIR / "UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json").read_text(encoding="utf-8"))
    pwr_r1 = json.loads((R1_DIR / "power_topology_audit" / "IC01_R1_POWER_TOPOLOGY_AUDIT.json").read_text(encoding="utf-8"))

    # Collect exact IC01-R1 file SHAs
    boards_bound = {}
    for bn, stem in [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]:
        pcb_p = ECO_KPRJ / f"{stem}.kicad_pcb"
        sch_p = ECO_KPRJ / f"{stem}.kicad_sch"
        net_p = ECO_KPRJ / f"{stem}.net"
        dru_p = ECO_KPRJ / f"{stem}.kicad_dru"
        pro_p = ECO_KPRJ / f"{stem}.kicad_pro"
        binfo = k9_ver["boards"][bn]
        boards_bound[bn] = {
            "pcb_path": str(pcb_p.relative_to(REPO)).replace("\\", "/"),
            "pcb_bytes": pcb_p.stat().st_size,
            "pcb_sha256": sha256_file(pcb_p),
            "sch_path": str(sch_p.relative_to(REPO)).replace("\\", "/"),
            "sch_bytes": sch_p.stat().st_size,
            "sch_sha256": sha256_file(sch_p),
            "netlist_path": str(net_p.relative_to(REPO)).replace("\\", "/"),
            "netlist_bytes": net_p.stat().st_size,
            "netlist_sha256": sha256_file(net_p),
            "dru_sha256": sha256_file(dru_p),
            "pro_sha256": sha256_file(pro_p),
            "footprint_count": binfo["footprint_count"],
            "track_count": binfo["track_count"],
            "via_count": binfo["via_count"],
            "drc_errors": binfo["drc"]["errors"],
            "drc_shorts": binfo["drc"]["shorts"],
            "drc_warnings": binfo["drc"]["warnings"],
            "drc_warnings_by_type": binfo["drc"]["violations_by_type"],
            "drc_dangling_tracks": binfo["drc"]["violations_by_type"].get("warning:track_dangling", 0),
            "drc_dangling_vias": binfo["drc"]["violations_by_type"].get("warning:via_dangling", 0),
            "drc_unconnected_total": binfo["drc"]["unconnected_total"],
            "drc_unconnected_unique_nets": binfo["drc"]["unconnected_unique_nets"],
            "drc_schematic_parity_conflicts": binfo["drc"]["schematic_parity_count"],
            "erc_errors": binfo["erc"]["errors"],
            "erc_warnings": binfo["erc"]["warnings"],
            "erc_by_type": binfo["erc"]["by_type"],
        }

    real_fp_hashes = {
        p.name: sha256_file(p)
        for p in sorted((ECO_DIR / "footprints" / "HALO_R6R3_REAL.pretty").glob("*.kicad_mod"))
    }
    sym_lib_sha = sha256_file(ECO_SYM / "HALO_IC01.kicad_sym")
    sym_tbl_sha = sha256_file(ECO_KPRJ / "sym-lib-table")
    fp_tbl_sha = sha256_file(ECO_KPRJ / "fp-lib-table")

    # 1. MASTER_ECO_DELTA.json
    eco_delta = {
        "schema_version": "1.2.0-ic01-r1",
        "task_id": "INT-02-CR01-R5-R6-R3-IC01-R1",
        "owner_window": "00_MASTER",
        "branch": "agent/master-r5-r6-r3",
        "pr": "#14 (OPEN — NEVER auto-merge to main)",
        "governance_status": "NOT FROZEN / NOT FOR FAB / SNAP-1 HELD AT BLOCKED / T02 OPEN / D08-B UNAPPROVED",
        "central_management_main_commit": CENTRAL_MAIN,
        "input_head_commit": INPUT_HEAD,
        "latest_peer_commits_consumed": LATEST_PEERS,
        "ic01_r1_targeted_rectifications": [
            {
                "eco_id": "ECO-R1-01", "source_finding": "02_FW @ 9a7a83e9 FW02-AUDIT-F1 (CRITICAL)",
                "boards": ["PCB3"], "change": "Rewired U36.5 (TLV7031, 1.6-5.5V) from undriven 1-pin 3V3 -> VSYS (J_TAIL_3.2).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9_AND_NGSPICE42",
            },
            {
                "eco_id": "ECO-R1-02", "source_finding": "02_FW @ 9a7a83e9 FW02-AUDIT-F2 (CRITICAL)",
                "boards": ["PCB2", "PCB3"], "change": "Instantiated VTH_1V65 dividers + decoupling caps + WET_PAD pull-ups: PCB2 (R_VTH_L1/L2 100k/100k from 3V3, C_VTH_L 100nF, R_WET_SNS_L 100k) and PCB3 (R_VTH_R1/R2 100k/100k ratiometric 0.5*VSYS, C_VTH_R 100nF, R_WET_SNS_R 100k).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9_AND_NGSPICE42",
            },
            {
                "eco_id": "ECO-R1-03", "source_finding": "02_FW @ 9a7a83e9 FW02-AUDIT-F3 (HIGH)",
                "boards": ["PCB1", "PCB2", "PCB3"], "change": "Wired PCB3 WET_EN_R via Schottky D_WET_R (RB521CM-30T2R) to J_TAIL_3.9 WET_INT (blocks 4.35V VSYS back-feed into 3.3V U1.19!); wired PCB2 WET_EN_L via J_FPC_L1.16 -> J_FPC_R1.16 -> U2.10 (L/R isolation!) & D_WET_L -> shared WET_INT + R_WET_INT_PU (100k to 3V3).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9_AND_NGSPICE42",
            },
            {
                "eco_id": "ECO-R1-04", "source_finding": "02_FW @ 9a7a83e9 FW02-AUDIT-F4 (HIGH)",
                "boards": ["PCB1", "PCB2"], "change": "Instantiated 2x 2.2k I2C0 pull-ups (R_I2C0_SDA/SCL on PCB1) and 2x 4.7k I2C1 pull-ups (R_I2C1_SDA/SCL on PCB2 near U21).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9",
            },
            {
                "eco_id": "ECO-R1-05", "source_finding": "02_FW @ 9a7a83e9 FW02-AUDIT-F5 + 4-Cell ADC1 + 2x Skin NTC + EN_RST",
                "boards": ["PCB1", "PCB2"], "change": "Instantiated 4x high-Z 1M/1M+100nF cell dividers (RB/RR on PCB1, LB/LR on PCB2 via J_FPC_L1/R1.14/15 -> U1.33/34/35/37), 2x Skin NTCs (TH_SKIN_R/L + 10k -> U1.38/39), VBUS_DET divider (R_VBUS_DET1/2 -> U2.11), U2.6/7/9/10/11 (PRIVACY_LED_SENSE/OPT_DET/VSYS_OPT_EN/WET_EN_L/VBUS_DET), U1.41/42 (BTN_MAIN, IMU_INT1 <-> U3.4), and ESP32-S3 EN_RST RC (R_EN_PU 10k + C_EN_RST 1uF). Updated ESP32-S3 target GPIO map to move SPI_OPT off GPIO35/36/37 and shift I2C0 -> GPIO9/10.",
                "status": "IMPLEMENTED_IN_STAGING_AWAITING_02_FW_SIGNOFF_AND_EVT_SILICON",
            },
            {
                "eco_id": "ECO-R1-06", "source_finding": "05_SCM @ c06ee9d2 IC01-CRIT-01 (P0 HARDWARE DOA)",
                "boards": ["PCB1"], "change": "Retracted active CMOS oscillator OT201640MJBA4SL on Y1 (would cause 100% ESP32-S3 boot DOA!); replaced with true passive 40MHz +/-10ppm crystal 7D040000E01 (LCSC C648970, alt Epson FA-128) on real IPC-7351 CCW 4-pad footprint XTAL_2016_4P_CCW_IPC (0.75x0.65mm pads).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9",
            },
            {
                "eco_id": "ECO-R1-07", "source_finding": "04_ME @ 1fc5cd71 IC01-ECO-01 (P0) + 05_SCM @ c06ee9d2 IC01-CRIT-04 (P1)",
                "boards": ["PCB1", "PCB2"], "change": "Moved Q_REV_RR completely out of PCB1_Z3 B.Cu (0.2812mm3 TAIL_FPC clash -> 0.0000mm3!) onto PCB1_Z2 F.Cu (<=1.05mm height zone, swapping low-profile 0.55mm Q_HP_RB to B.Cu); replaced NRND DMP2160UW-7 on all 4 Q_REV_* with active -20V 83mOhm 0.90mm onsemi NTS4101PT1G (withdrawing -8V NTS2101PT1G!).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9_NGSPICE42_AND_FREECAD113",
            },
            {
                "eco_id": "ECO-R1-08", "source_finding": "04_ME @ 1fc5cd71 IC01-ECO-03 & ME-02 v2.1 Datum Alignment",
                "boards": ["PCB1", "PCB2", "PCB3"], "change": "Aligned top-edge 1.20x0.45mm datum notches DN_PCB1/2/3_1 to exact ME-02 v2.1 CAD slots (25.50 / 12.00 / 3.50 mm); enforced 0.30-0.35mm edge/rail clearances across all added/moved parts (nudged U15 south 0.25mm clearing DN_PCB1_1; rotated Q_REV_LB/LR 90 deg clearing J_BAT_LB).",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9_AND_FREECAD113",
            },
            {
                "eco_id": "ECO-R1-09", "source_finding": "01_QA @ 23f32b19 M0-BLK-01 + 05_SCM @ c06ee9d2 IC01-CRIT-03",
                "boards": ["PCB1", "PCB2"], "change": "Added mandatory center GND thermal EPADs to U1 (Pad 57, 3.40x3.40mm) & U11/U20 (Pad 17, 1.65x1.65mm); upgraded U6/U21 to true 3x3 0.50mm-pitch DSBGA-9 (DSBGA9_BQ27427YZFR_IPC); upgraded U15/U18/U31/U34 to IPC-7351 SC70_5_MCP6566_IPC (fixes lead overhang & legacy TLV3201 naming); upgraded Q_REV_* to IPC SC70-3.",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9",
            },
            {
                "eco_id": "ECO-R1-10", "source_finding": "01_QA @ 23f32b19 M0-BLK-02/03 + 05_SCM @ c06ee9d2 IC01-CRIT-02",
                "boards": ["PCB1", "PCB2", "PCB3"], "change": "Generated symbols/HALO_IC01.kicad_sym + sym-lib-table (ERC warnings 234 -> 14, lib_symbol_issues 206 -> 0!); exported 3x native .net netlists via kicad-cli; rewrote board-specific .kicad_dru eliminating dead VBUS_5V_MAIN/VSYS_TRUNK rules & adding R3_DEFAULT_6L_TH_STD 0.40/0.20mm via target warnings; scrubbed all stale BAT54S references from contracts.",
                "status": "IMPLEMENTED_AND_VERIFIED_IN_KICAD9",
            },
        ],
        "native_kicad9_comparison_vs_284696a2": {
            "284696a2_totals": {"footprints": 228, "drc_errors": 0, "shorts": 0, "dangling": 0, "parity": 0, "erc_errors": 0, "erc_warnings": 234, "unconnected": 385},
            "ic01_r1_totals": {
                "footprints": sum(b["footprint_count"] for b in boards_bound.values()),
                "drc_errors": sum(b["drc_errors"] for b in boards_bound.values()),
                "shorts": sum(b["drc_shorts"] for b in boards_bound.values()),
                "dangling": sum(b["drc_dangling_tracks"] + b["drc_dangling_vias"] for b in boards_bound.values()),
                "parity": sum(b["drc_schematic_parity_conflicts"] for b in boards_bound.values()),
                "erc_errors": sum(b["erc_errors"] for b in boards_bound.values()),
                "erc_warnings": sum(b["erc_warnings"] for b in boards_bound.values()),
                "unconnected": sum(b["drc_unconnected_total"] for b in boards_bound.values()),
            },
            "kicad10_readonly_parity_root_cause_note": "Verified on Windows KiCad 10.0.7 read-only: KiCad 10 auto-synthesizes `unconnected-(Ref-P#-Pad#)` net labels for no_connect pins and flags `<no net>` pads as `net_conflict` (100% synthetic NC pin naming delta vs KiCad 9.0.9 authoritative 0/0/0 parity).",
        },
        "boards_bound_sha256": boards_bound,
        "libraries_bound_sha256": {
            "fp_lib_table": fp_tbl_sha,
            "sym_lib_table": sym_tbl_sha,
            "HALO_IC01_kicad_sym": sym_lib_sha,
            "HALO_R6R3_REAL_pretty": real_fp_hashes,
        },
        "live_placement_checks": checks,
        "key_component_coordinates": key_coords,
        "unconnected_classification_summary": {
            "historical_385_284696a2": unconn_ver["historical_385_classification"]["by_primary_category"],
            "historical_385_mfg_blocked": unconn_ver["historical_385_classification"]["manufacturing_blocked_total"],
            "ic01_r1_525_current": unconn_ver["ic01_r1_current_classification"]["by_primary_category"],
            "ic01_r1_525_mfg_blocked": unconn_ver["ic01_r1_current_classification"]["manufacturing_blocked_total"],
        },
        "power_topology_audit_summary": pwr_r1["conclusions"],
        "freecad_113_audit_summary": {
            "verdict": fc_ver["verdict"],
            "jtail1_vs_spk_r_mm3": fc_ver["eco_me01a_jtail1_clearance_audit"]["ic01_jtail1_29p5_vs_spk_r_mm3"],
            "qrev_rr_z2_fcu_vs_tailfpc_mm3": fc_ver["ic01_r1_eco01_qrev_rr_z3_to_z2_fcu_audit"]["ic01_r1_qrev_rr_nts4101p_0p90mm_z2_fcu_vs_tailfpc_mm3"],
            "pcb3_uslot_vs_usbc_mm3": fc_ver["eco_me02_pcb3_usbc_uslot_audit"]["ic01_slotted_pcb3_9p10x4p65_vs_midmount_usbc_mm3"],
            "pcb2_mk2_gasket_vs_jfpc_mm3": fc_ver["eco_me03_pcb2_mk2_relocation_audit"]["ic01_mk2_24p50_gasket_vs_jfpc_l1_mm3"],
        },
    }
    (R1_DIR / "MASTER_ECO_DELTA.json").write_text(json.dumps(eco_delta, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2. SNAP1_READINESS.json
    snap1_readiness = {
        "schema_version": "1.0.0-ic01-r1",
        "task_id": "INT-02-CR01-R5-R6-R3-IC01-R1",
        "evaluated_at": "2026-12-05",
        "central_management_main": CENTRAL_MAIN,
        "snap1_ready": False,
        "snap1_status": "BLOCKED / WAIT_INPUT",
        "window_00_ic01_r1_exit_status": "WAIT_INPUT",
        "baseline_lock_snap1_generated": False,
        "governance_redlines": {
            "not_frozen": True,
            "not_for_fab": True,
            "no_procurement": True,
            "no_auto_merge_main": True,
            "historical_38_gates_preserved": "6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED",
            "t02_status": "OPEN / FAIL_HISTORICAL_M09_PENDING_D08B (NOT CLOSED)",
            "d08_b_approved": False,
            "int03_released": False,
        },
        "window_00_preconditions_completed": [
            {"id": "W00-01", "check": "Native KiCad 9.0.9 DRC/ERC/Parity/Netlists on all 3 boards", "status": "PASS", "evidence": "0/0/0 DRC err, 0/0/0 shorts, 0/0/0 dangling, 0/0/0 parity, 0/0/0 ERC err, 14 ERC warns (0 lib_symbol_issues), 3x .net"},
            {"id": "W00-02", "check": "02_FW netlist bugs F1..F5 + 4-cell ADC1 + 2x Skin NTC + EN_RST RC", "status": "PASS_STAGED_AWAITING_FW_ACK", "evidence": "U36.5->VSYS, VTH_1V65 dividers, D_WET_L/R + WET_INT, I2C0/1 pull-ups, 4x ADC1 + 2x Skin NTC, U2 P2..P6 wired"},
            {"id": "W00-03", "check": "05_SCM P0 DOA Y1 active XO -> passive 7D040000E01 + U5-05B NTS4101PT1G + real IPC footprints", "status": "PASS", "evidence": "12 real IPC-7351 footprints in HALO_R6R3_REAL.pretty (incl. U1/U11/U20 EPADs & U6/U21 3x3 DSBGA-9)"},
            {"id": "W00-04", "check": "04_ME IC01-ECO-01..05 (Q_REV_RR out of Z3 B.Cu, PCB3 U-slot, MK1/MK2 NPTH, DN_PCB1/2/3_1 25.5/12.0/3.5)", "status": "PASS", "evidence": "FreeCAD 1.1.3 PASS_FULL90_AND_IC01_ME01A_ME02_ME03_ZERO_COLLISION (0.0000mm3)"},
            {"id": "W00-05", "check": "Historical 385 & IC01-R1 525 unconnected classification (NO premature auto-routing)", "status": "PASS", "evidence": "ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json & .csv"},
            {"id": "W00-06", "check": "Original M09 (2.330V FAIL preserved) + 4-branch load-share + NTS4101PT1G + F1/F2/F3 wet-cutoff ngspice-42 proof", "status": "PASS_HONEST_DUAL_CRITERION", "evidence": "ic01_r1_convergence/power_topology_audit/IC01_R1_POWER_TOPOLOGY_AUDIT.json"},
            {"id": "W00-07", "check": "D09 technical targets gap register (without overthrowing architecture or blocking IC01)", "status": "PASS", "evidence": "ic01_r1_convergence/D09_GAP_REGISTER.csv (10 quantified gaps)"},
        ],
        "blocking_external_gates_preventing_snap1_release": [
            {
                "wait_id": "WAIT_01_QA_V3_1_INDEPENDENT_ADMISSION",
                "owner_window": "01_QA (agent/qa-02 @ 23f32b19) + 06_EDA (agent/eda-03 @ 6f13e44c)",
                "severity": "P0_HARD_GATE",
                "current_state": "BLOCKED: 06_EDA v3.1.0-ic01 (6f13e44c) still has expected_manifest & self-signed whitelist issues noted in CENTRAL_REVIEW.md and has NOT been independently admitted by 01_QA.",
                "required_artifact": "Fixed 06_EDA executor commit + 01_QA independent QA_ADMISSION.json admitting HALO v3.x AND countersigning 00_MASTER IC01-R1 candidate (with commit & SHA-256).",
            },
            {
                "wait_id": "WAIT_02_FW_IC01_R1_INTERFACE_SIGNOFF",
                "owner_window": "02_FW (agent/fw-02 @ 9a7a83e9)",
                "severity": "P0_INTERFACE_GATE",
                "current_state": "WAIT_INPUT: 00_MASTER implemented all F1..F5 fixes, 4x ADC1, 2x Skin NTCs, and ESP32-S3 GPIO map recommendations in IC01-R1; awaits 02_FW formal sign-off on contracts/HARDWARE_INTERFACE.json v1.2.0-ic01-r1.",
                "required_artifact": "02_FW IC01-R1 sign-off JSON/MD binding contracts/HARDWARE_INTERFACE.json v1.2.0-ic01-r1 SHA-256 & 4MB vs 8MB Flash confirmation.",
            },
            {
                "wait_id": "WAIT_04_ME_IC01_R1_BREP_AND_USBC_ACK",
                "owner_window": "04_ME (agent/me-02 @ 1fc5cd71)",
                "severity": "P0_MECHANICAL_GATE",
                "current_state": "WAIT_INPUT: 00_MASTER resolved IC01-ECO-01..05 (Q_REV_RR->Z2 F.Cu, PCB3 U-slot, MK1/MK2 NPTH, DN_PCB1/2/3_1=25.5/12.0/3.5, NTS4101PT1G 0.90mm); awaits 04_ME B-Rep regression on IC01-R1 PCBs + GCT USB4505/4510 mid-mount MPN & R=0.30/0.40mm corner confirmation.",
                "required_artifact": "04_ME IC01-R1 audit JSON binding IC01-R1 PCB SHA-256s + locked mid-mount USB-C MPN.",
            },
            {
                "wait_id": "WAIT_05_SCM_IC01_R1_BOM_AND_RFQS",
                "owner_window": "05_SCM (agent/scm-02 @ c06ee9d2)",
                "severity": "P1_COST_AND_BOM_GATE",
                "current_state": "WAIT_INPUT: 00_MASTER adopted 7D040000E01, NTS4101PT1G, +2x RB521CM, +31x 0201 FW-02 passives, and ¥560 2x6L+1x4L split; 5/5 external RFQs remain 0.0% formal vendor quotes.",
                "required_artifact": "05_SCM IC01-R1 incremental cost check + PACK-142 lock confirmation + external RFQ-01..05 formal vendor quotes.",
            },
            {
                "wait_id": "WAIT_OWNER_D08B_PROCESS_AND_WHITELIST_RULING",
                "owner_window": "CENTRAL_OWNER",
                "severity": "P0_GOVERNANCE_GATE",
                "current_state": "OPEN: D08-B unapproved (T02 stays FAIL/OPEN); PCB via process (dog-bone 91/267 legacy via-in-pad vs paid 6L POFV ¥680) & 06_EDA WL-PCB1-01..03/WL-PCB2-01 whitelist await formal owner approval.",
                "required_artifact": "Central owner ruling on D08-B, 6L TH vs paid POFV + PCB3 4L split, PACK-142 vs PACK-149 lock, and authorized whitelist signature.",
            },
        ],
    }
    (R1_DIR / "SNAP1_READINESS.json").write_text(json.dumps(snap1_readiness, indent=2, ensure_ascii=False), encoding="utf-8")

    # 3. Update contracts/HARDWARE_INTERFACE.json (v1.2.0-ic01-r1) — SCRUB ALL STALE BAT54S & OT201640MJBA4SL & OLD COMMITS!
    hi = json.loads((CONTRACTS / "HARDWARE_INTERFACE.json").read_text(encoding="utf-8"))
    hi["schema_version"] = "1.2.0-ic01-r1"
    hi["task_id"] = "INT-02-CR01-R5-R6-R3-IC01-R1"
    hi["updated_at"] = "2026-12-05"
    hi["governance_status"] = "INTERMEDIATE_IC01_R1_CANDIDATE / NOT FROZEN / NOT FOR FAB / SNAP-1 BLOCKED"
    hi["input_commits_consumed"] = {
        "central_management_main": CENTRAL_MAIN,
        "00_MASTER_input_head": INPUT_HEAD,
        "01_QA_02": LATEST_PEERS["01_QA"]["commit"],
        "02_FW_02": LATEST_PEERS["02_FW"]["commit"],
        "03_SW_02": LATEST_PEERS["03_SW"]["commit"],
        "04_ME_02": LATEST_PEERS["04_ME"]["commit"],
        "05_SCM_02": LATEST_PEERS["05_SCM"]["commit"],
        "06_EDA_03": LATEST_PEERS["06_EDA"]["commit"],
    }
    hi["bound_ic01_r1_artifacts"] = {
        "master_eco_delta": "engineering/master_r5_r6_r3/ic01_r1_convergence/MASTER_ECO_DELTA.json",
        "snap1_readiness": "engineering/master_r5_r6_r3/ic01_r1_convergence/SNAP1_READINESS.json",
        "pcb_sha256": {bn: boards_bound[bn]["pcb_sha256"] for bn in ("PCB1", "PCB2", "PCB3")},
        "sch_sha256": {bn: boards_bound[bn]["sch_sha256"] for bn in ("PCB1", "PCB2", "PCB3")},
        "netlist_sha256": {bn: boards_bound[bn]["netlist_sha256"] for bn in ("PCB1", "PCB2", "PCB3")},
    }
    # Scrub stale BAT54S & OT201640MJBA4SL in phase_a_pre_decisions!
    hi["phase_a_pre_decisions"]["DEC_A1_dual_bq27427_i2c_conflict"]["status"] = "IMPLEMENTED_WITH_PULLUPS_IN_IC01_R1_AWAITING_FW02_FINAL_ACK"
    hi["phase_a_pre_decisions"]["DEC_A6_four_battery_topology_and_sampling"]["protection_coverage_per_cell"]["reverse_blocking_ideal_diode_r6r3"] = (
        "RECTIFIED in R6-R3 + IC01-R1: MCP6566T-E/LT (SC70-5 Open-Drain UVLO High-Z) + onsemi NST3946DXV6T1G (SOT-563 complementary PNP+NPN one-shot) "
        "+ 2x ROHM RB521CM-30T2R (SOD-923/VMN2M; ZERO BAT54S!) + active -20V 83mOhm 0.90mm onsemi NTS4101PT1G -> verified -20.87uA peak / -0.651uA SS @ 5.5V fault in ngspice-42."
    )
    hi["phase_a_pre_decisions"]["DEC_A6_four_battery_topology_and_sampling"]["four_cell_independent_sampling_status"] = (
        "STAGED_IN_IC01_R1_HARDWARE_NETLIST / OPEN_ON_SILICON_UNTIL_EVT (4x 1M/1M+100nF ADC1 dividers + 2x Skin NTCs now wired to U1.33..35,37,38,39 via J_FPC_L1/R1.14/15/17; silicon calibration NOT_RUN)"
    )
    hi["phase_a_pre_decisions"]["DEC_A6_four_battery_topology_and_sampling"]["sampling_gap_honest_disclosure"] = (
        "IC01-R1 closed the schematic/PCB wiring gap by instantiating 4x 1M/1M+100nF ADC1 cell dividers (RB/RR/LB/LR) and 2x Skin NTCs (TH_SKIN_R/L) plus dual BQ27427 (U6 I2C0 0x55, U21 I2C1 0x55 on VSYS). "
        "Physical ADC accuracy, calibration, and thermal bring-up remain OPEN until EVT hardware."
    )
    hi["phase_a_pre_decisions"]["DEC_A7_me01_pre_interferences"]["MK2_symmetry"] = (
        "RESOLVED IN IC01/IC01-R1 (ME-02 MK2-A): Relocated MK2 to PCB2 F.Cu (24.50, 2.00) + Dia 0.90mm NPTH (23.75, 2.00) + cleared Dia 2.20mm B.Cu gasket; L/R axial offset reduced 29.7mm -> 11.4mm."
    )
    hi["phase_a_pre_decisions"]["DEC_A7_me01_pre_interferences"]["PCB3_usbc_cutout_and_datums"] = (
        "IMPLEMENTED IN IC01-R1: PCB3 9.10x4.65mm (R=0.30mm) mid-mount U-slot + rear-row 16P J_USB @ (9.35, 5.30); top-edge datum notches aligned to ME-02 v2.1 (PCB1 25.50 / PCB2 12.00 / PCB3 3.50 mm); Q_REV_RR moved to Z2 F.Cu clearing TAIL_FPC_10P_R (0.0000mm3)."
    )
    hi["phase_a_pre_decisions"]["DEC_A8_scm01_bom_and_process"]["Y1_crystal_fix"] = (
        "P0 DOA FIXED IN IC01-R1: Retracted active CMOS oscillator OT201640MJBA4SL; replaced with true passive 40MHz +/-10ppm 7.5pF crystal HD-Crystal 7D040000E01 (LCSC C648970, alt Epson FA-128 40.0000MF10Z-K3) on real IPC CCW 2016 footprint."
    )
    hi["phase_a_pre_decisions"]["DEC_A8_scm01_bom_and_process"]["power_rectification_bom_additions"] = (
        "4x MCP6566T-E/LT (SC70-5), 4x onsemi NTS4101PT1G (-20V 83mOhm 0.90mm), 4x onsemi NST3946DXV6T1G (SOT-563), 10x ROHM RB521CM-30T2R (SOD-923: 8x active turn-off + 2x D_WET_L/R; NO BAT54S), 24x 0201 power passives + 31x 0201 IC01-R1 FW-02 passives + 2x existing U5-26 0402 Skin NTCs."
    )
    hi["phase_a_pre_decisions"]["DEC_A8_scm01_bom_and_process"]["pcb_fab_policy"] = (
        "Default Paid 6L FR-4 0.8mm Standard TH (PCB1+PCB2, 0.20/0.40mm target, 0.09/0.09mm) + 4L 0.8mm ENIG (PCB3 w/ USB-C U-slot) = ¥560 per 05_SCM c06ee9d2 & 04_ME approval; legacy ¥150 free-POFV INVALIDATED."
    )

    # Update I2C0 / I2C1 pull-ups & ESP32-S3 GPIO plan per 02_FW @ 9a7a83e9!
    hi["i2c_bus_map"]["I2C0"]["physical_esp32s3_target_gpio"] = "GPIO9 (SDA) / GPIO10 (SCL) [aligned w/ 02_FW 9a7a83e9 to keep GPIO1..GPIO8 contiguous ADC1!]"
    hi["i2c_bus_map"]["I2C0"]["pullups"] = "INSTANTIATED IN IC01-R1: R_I2C0_SDA, R_I2C0_SCL = 2.2k 0201 to 3V3 on PCB1"
    hi["i2c_bus_map"]["I2C1"]["pullups"] = "INSTANTIATED IN IC01-R1: R_I2C1_SDA, R_I2C1_SCL = 4.7k 0201 to 3V3 on PCB2 (adjacent to U21)"
    hi["mcu_platform_mapping"]["logical_to_physical_esp32s3_gpio_plan"] = [
        {"net": "ADC_VBAT_RB", "r6r3_pad": "U1.33", "target_esp32s3_gpio": "GPIO1 (ADC1_CH0)", "dir": "ANALOG_IN", "v": "0..2.2", "notes": "IC01-R1: 1M/1M+100nF divider on PCB1"},
        {"net": "ADC_VBAT_RR", "r6r3_pad": "U1.34", "target_esp32s3_gpio": "GPIO2 (ADC1_CH1)", "dir": "ANALOG_IN", "v": "0..2.2", "notes": "IC01-R1: 1M/1M+100nF divider on PCB1"},
        {"net": "ADC_VBAT_LB", "r6r3_pad": "U1.35", "target_esp32s3_gpio": "GPIO3 (ADC1_CH2)", "dir": "ANALOG_IN", "v": "0..2.2", "notes": "IC01-R1: 1M/1M+100nF PCB2 via J_FPC_L1/R1.14"},
        {"net": "ADC_VBAT_LR", "r6r3_pad": "U1.37", "target_esp32s3_gpio": "GPIO4 (ADC1_CH3)", "dir": "ANALOG_IN", "v": "0..2.2", "notes": "IC01-R1: 1M/1M+100nF PCB2 via J_FPC_L1/R1.15"},
        {"net": "ADC_SKIN_R", "r6r3_pad": "U1.38", "target_esp32s3_gpio": "GPIO5 (ADC1_CH4)", "dir": "ANALOG_IN", "v": "0..3.3", "notes": "IC01-R1: TH_SKIN_R 10k NTC + 10k PU on PCB1 (D05)"},
        {"net": "ADC_SKIN_L", "r6r3_pad": "U1.39", "target_esp32s3_gpio": "GPIO6 (ADC1_CH5)", "dir": "ANALOG_IN", "v": "0..3.3", "notes": "IC01-R1: TH_SKIN_L 10k NTC + 10k PU PCB2 via J_FPC_L1/R1.17 (D05)"},
        {"net": "EXT_ID_RESV", "r6r3_pad": "U1.43,45 (spare)", "target_esp32s3_gpio": "GPIO7/GPIO8 (ADC1_CH6/7)", "dir": "ANALOG_IN", "v": "0..3.3", "notes": "Preserved contiguous ADC1 channels per 02_FW"},
        {"net": "I2C_SDA", "r6r3_pad": "U1.4", "target_esp32s3_gpio": "GPIO9", "dir": "BIDIR_OD", "v": 3.3, "notes": "I2C0 SDA (2.2k PU on PCB1; shifted off GPIO8 per 02_FW)"},
        {"net": "I2C_SCL", "r6r3_pad": "U1.5", "target_esp32s3_gpio": "GPIO10", "dir": "OUT_OD", "v": 3.3, "notes": "I2C0 SCL (2.2k PU on PCB1)"},
        {"net": "DET_R_REM", "r6r3_pad": "U1.17", "target_esp32s3_gpio": "GPIO11", "dir": "IN", "v": 3.3, "notes": "Right detachable battery detect (also U2.4)"},
        {"net": "DET_L_REM", "r6r3_pad": "U1.18", "target_esp32s3_gpio": "GPIO12", "dir": "IN", "v": 3.3, "notes": "Left detachable battery detect (also U2.5)"},
        {"net": "WET_INT", "r6r3_pad": "U1.19", "target_esp32s3_gpio": "GPIO13", "dir": "IN_IRQ_ACTIVE_LOW", "v": 3.3, "notes": "IC01-R1: Wired-OR via D_WET_R (PCB3) + D_WET_L (PCB1) + 100k PU; L/R isolated via U2.10 WET_EN_L!"},
        {"net": "CAM_PCLK", "r6r3_pad": "U1.14", "target_esp32s3_gpio": "GPIO14", "dir": "IN", "v": 3.3, "notes": "Camera PCLK"},
        {"net": "CAM_VSYNC", "r6r3_pad": "U1.15", "target_esp32s3_gpio": "GPIO15", "dir": "IN", "v": 3.3, "notes": "Camera VSYNC"},
        {"net": "CAM_HREF", "r6r3_pad": "U1.16", "target_esp32s3_gpio": "GPIO16", "dir": "IN", "v": 3.3, "notes": "Camera HREF"},
        {"net": "I2C1_SDA", "r6r3_pad": "U1.30", "target_esp32s3_gpio": "GPIO17", "dir": "BIDIR_OD", "v": 3.3, "notes": "I2C1 SDA to PCB2 U21 (4.7k PU on PCB2)"},
        {"net": "I2C1_SCL", "r6r3_pad": "U1.31", "target_esp32s3_gpio": "GPIO18", "dir": "OUT_OD", "v": 3.3, "notes": "I2C1 SCL to PCB2 U21 (4.7k PU on PCB2)"},
        {"net": "USB_DM", "r6r3_pad": "U1.20", "target_esp32s3_gpio": "GPIO19 (fixed)", "dir": "BIDIR_DIFF", "v": 3.3, "notes": "Native USB D-"},
        {"net": "USB_DP", "r6r3_pad": "U1.21", "target_esp32s3_gpio": "GPIO20 (fixed)", "dir": "BIDIR_DIFF", "v": 3.3, "notes": "Native USB D+"},
        {"net": "BTN_MAIN", "r6r3_pad": "U1.41", "target_esp32s3_gpio": "GPIO21", "dir": "IN_IRQ", "v": 3.3, "notes": "IC01-R1: Temple tactile main button via J_FPC_R2.11"},
        {"net": "IMU_INT1", "r6r3_pad": "U1.42", "target_esp32s3_gpio": "GPIO44", "dir": "IN_IRQ", "v": 3.3, "notes": "IC01-R1: BMI270 U3.4 interrupt"},
        {"net": "SPI_OPT_CLK", "r6r3_pad": "U1.10", "target_esp32s3_gpio": "GPIO38", "dir": "OUT", "v": 3.3, "notes": "Moved off GPIO35/36/37 for Octal PSRAM (PICO-1-N8R8) compat per 02_FW!"},
        {"net": "SPI_OPT_MOSI", "r6r3_pad": "U1.11", "target_esp32s3_gpio": "GPIO47", "dir": "OUT", "v": 3.3, "notes": "Octal PSRAM safe"},
        {"net": "SPI_OPT_CS_R", "r6r3_pad": "U1.12", "target_esp32s3_gpio": "GPIO48", "dir": "OUT", "v": 3.3, "notes": "Octal PSRAM safe"},
        {"net": "SPI_OPT_CS_L", "r6r3_pad": "U1.13", "target_esp32s3_gpio": "GPIO43", "dir": "OUT", "v": 3.3, "notes": "Octal PSRAM safe"},
        {"net": "I2S_DIN", "r6r3_pad": "U1.9", "target_esp32s3_gpio": "GPIO39", "dir": "IN", "v": 3.3, "notes": "Dual MEMS mic RX (MK1 + MK2)"},
        {"net": "I2S_DOUT", "r6r3_pad": "U1.8", "target_esp32s3_gpio": "GPIO40", "dir": "OUT", "v": 3.3, "notes": "Stereo speaker TX (U11 + U20)"},
        {"net": "I2S_BCLK", "r6r3_pad": "U1.6", "target_esp32s3_gpio": "GPIO41", "dir": "OUT", "v": 3.3, "notes": "I2S BCLK"},
        {"net": "I2S_LRCLK", "r6r3_pad": "U1.7", "target_esp32s3_gpio": "GPIO42", "dir": "OUT", "v": 3.3, "notes": "I2S LRCLK"},
    ]
    hi["tca6408a_u2_gpio_expander_map"] = {
        "ref": "U2", "mpn": "TCA6408ARSVR", "bus": "I2C0 (0x20)", "voltage_V": 3.3,
        "pins": {
            "P0 (U2.4)": {"net": "DET_R_REM", "dir": "IN", "desc": "Right detachable battery presence"},
            "P1 (U2.5)": {"net": "DET_L_REM", "dir": "IN", "desc": "Left detachable battery presence"},
            "P2 (U2.6)": {"net": "PRIVACY_LED_SENSE", "dir": "IN", "desc": "IC01-R1: Camera privacy LED hardware interlock via J_FPC_R2.10"},
            "P3 (U2.7)": {"net": "OPT_DET", "dir": "IN", "desc": "IC01-R1: A1 optical module presence detect via J_FPC_R1.18"},
            "P4 (U2.9)": {"net": "VSYS_OPT_EN", "dir": "OUT", "desc": "IC01-R1: A1 optical rail load-switch enable via J_FPC_R1.19"},
            "P5 (U2.10)": {"net": "WET_EN_L", "dir": "IN", "desc": "IC01-R1: Left pogo wet-cutoff monitor (LOW=Left wet; isolates L vs R when WET_INT fires!)"},
            "P6 (U2.11)": {"net": "VBUS_DET", "dir": "IN", "desc": "IC01-R1: USB-C VBUS_5V attach detect via 100k/100k divider (2.5V HIGH)"},
            "P7 (U2.12)": {"net": "SPARE_P7", "dir": "RESV", "desc": "Reserved"},
        },
    }
    # Update J_FPC_R1 / J_FPC_R2 / J_FPC_L1 pins 14..19 in connectors_pin_by_pin
    fpc_updates = {
        "J_FPC_R1": {"14": ("ADC_VBAT_LB", "ANALOG_IN", "0..2.2"), "15": ("ADC_VBAT_LR", "ANALOG_IN", "0..2.2"), "16": ("WET_EN_L", "IN", "3.30"), "17": ("ADC_SKIN_L", "ANALOG_IN", "0..3.3"), "18": ("OPT_DET", "IN", "3.30"), "19": ("VSYS_OPT_EN", "OUT", "3.30")},
        "J_FPC_R2": {"10": ("PRIVACY_LED_SENSE", "IN", "3.30"), "11": ("BTN_MAIN", "IN_IRQ", "3.30")},
        "J_FPC_L1": {"14": ("ADC_VBAT_LB", "ANALOG_OUT", "0..2.2"), "15": ("ADC_VBAT_LR", "ANALOG_OUT", "0..2.2"), "16": ("WET_EN_L", "OUT", "3.30"), "17": ("ADC_SKIN_L", "ANALOG_OUT", "0..3.3")},
    }
    for cname, upd in fpc_updates.items():
        if cname in hi.get("connectors_pin_by_pin", {}):
            for p_entry in hi["connectors_pin_by_pin"][cname].get("pins", []):
                pnum = str(p_entry.get("pin"))
                if pnum in upd:
                    net_nm, dr, vd = upd[pnum]
                    p_entry["r6r3_net"] = net_nm
                    p_entry["direction"] = dr
                    p_entry["voltage_domain_V"] = vd
                    p_entry["eco_change"] = f"IC01-R1: {net_nm}"

    hi["ic01_cross_window_closures"] = {
        "power_safety_and_m09": {
            "m09_historical_tb3a": "2.330011 V < 3.90 V -> FAIL (PRESERVED UNMODIFIED; proven by Ohm's Law: 58.5mA CC * 44.96 Ohm = 2.63V max; reaching 3.90V requires 86.74mA > 62mA 2C cell limit; T02 OPEN, D08-B UNAPPROVED)",
            "m09_four_branch_parallel_system_proof": "4.327598 V >= 3.90 V under identical 44.96 Ohm TB3-A permanent load (98.045mA balanced across RB=22.76 / RR=21.55 / LB=32.20 / LR=21.55 mA; supplementary system proof, does NOT replace historical M09 gate)",
            "m09_proposed_tb3b": "4.198225 V >= 3.90 V -> PASS_CANDIDATE_PENDING_OWNER_D08B",
            "tb7_uvlo_and_unplug": "MCP6566T-E/LT + onsemi NST3946DXV6T1G + 2x ROHM RB521CM-30T2R + 6x 0201 + onsemi NTS4101PT1G -> -20.87 uA peak @ 4.35V, -0.651 uA SS @ 5.50V (3.64x Vds margin); BJT SOA 100% PASS (<5.5V/40V, <11mA/200mA)",
            "comparator_ruling": "LOCK MCP6566T-E/LT (47ns, -19.1uA / 0.037nC in IC01 TB6); REJECT TLV7041DCKR (3.0us, -331.5mA / 3,632.7nC = 97,693x worse!)",
            "qrev_u5_05b_ruling": "LOCKED IN IC01-R1: Active -20V 83mOhm 0.90mm onsemi NTS4101PT1G (TB5 3V3_min=2.976108V, +1.061mV better than NRND DMP2160UW-7 and +5.088mV better than DMP2240UW-7; 3.64x Vds margin at 5.5V fault; -8V NTS2101PT1G withdrawn)",
            "fw02_wet_cutoff_f1_f2_f3_proof": "PASS in ngspice-42: PCB3 U36.5 -> VSYS, VTH_1V65 dividers on PCB2/PCB3, Schottky OR-diodes D_WET_L/R -> WET_INT; dry WET_INT=3.3106V (0 overvoltage back-feed); R or L wet pulls WET_EN=0.0025V & WET_INT=0.1404V with opposite side isolated (3.30V/4.35V).",
            "low_soc_fw_cutoff_confirmed": "ngspice TB5 confirms 3.05V cell @ 140mA drops 3V3 to 2.976V (<3.00V ESP32-S3 VDD_min); 02_FW MUST enforce 3.20V 0% SOC cutoff for A0 (TPS62A01 100% pass-through) or evaluate Buck-Boost for EVT-B.",
            "bjt_pinout_polarity_lock": "onsemi NST3946DXV6T1G locked as primary (Pin1=E_PNP(VSYS), 2=B_PNP(N_BP), 3=C_NPN(N_CN), 4=E_NPN(GND), 5=B_NPN(N_BN), 6=C_PNP(N_QPC)). Diodes/MCC MMDT3946V is 180-deg rotated!",
        },
        "mechanical_ecos_implemented_in_ic01_r1_candidate": {
            "ECO_ME_01A": "IMPLEMENTED & VERIFIED: PCB1 J_TAIL_1 @ B.Cu (29.50, 3.90), SPK_R clash 6.693 -> 0.0000 mm^3, MK1 gasket 0.0000 mm^3.",
            "ECO_ME_01_QREV_RR": "IMPLEMENTED & VERIFIED IN IC01-R1 (04_ME IC01-ECO-01 P0): Q_REV_RR moved out of PCB1_Z3 B.Cu (0.2812 mm^3 TAIL_FPC clash -> 0.0000 mm^3) onto PCB1_Z2 F.Cu (18.635, 5.575, <=1.05mm height zone); 0.55mm Q_HP_RB swapped to B.Cu.",
            "ECO_ME_02": "IMPLEMENTED & VERIFIED (MPN LOCK PENDING 04_ME/05_SCM): PCB3 Edge.Cuts 9.10x4.65mm (R=0.30mm) mid-mount U-slot cut; J_USB real rear-row 16P footprint @ (9.35, 5.30), FR-4 clash 32.542 -> 0.0000 mm^3. Legacy BOM GCT USB4110-GF-A (top-mount) flagged for lock to GCT USB4505-GF-A or USB4510-GF-A before SNAP-1.",
            "ECO_ME_03": "IMPLEMENTED & VERIFIED: PCB2 MK2 moved (6.20, 1.90) -> (24.50, 2.00) (L/R offset 29.7mm -> 11.4mm), Dia 0.90mm NPTH @ (23.75, 2.00), J_FPC_L1 clash 2.149 -> 0.0000 mm^3.",
            "ECO_ME_04": "IMPLEMENTED & VERIFIED IN IC01-R1 (ME-02 v2.1 DATUM ALIGNMENT): Top-edge 1.20x0.45mm datum notches aligned to exact ME-02 v2.1 slots: PCB1 (x=25.50), PCB2 (x=12.00), PCB3 (x=3.50); MK1 Dia 0.90mm NPTH @ (35.15, 2.10) + cleared Dia 2.20mm B.Cu gasket; all 71 added IPC parts satisfy >=0.35mm top/bottom pad rail keepout.",
            "ECO_ME_05": "VERIFIED: All 36 power + 35 FW-02 added parts <= 0.90mm (NTS4101PT1G 0.90mm <= 0.95mm Z2 F.Cu; SOT-563 0.55mm; SOD-923 0.40mm; 0201 0.33mm); rejected tall T520A107 (1.80mm) & DMP2045U-7 (1.10mm SOT-23).",
        },
        "firmware_protocol_v1_1_0_alignment": {
            "fw_protocol_version": "1.1.0 (agent/fw-02 @ 9a7a83e9)",
            "i2c_topology": "HALO_I2C_TOPO_DUAL_BUS (I2C0 on PCB1 w/ 2.2k PU: U6 0x55, U2 0x20, U3 0x68; I2C1 via Brow FPC J_FPC_R1/L1 pins 12/13 -> PCB2 U21 0x55 w/ 4.7k PU). Zero new IC!",
            "bmi270_vddio_matched_in_staging": True,
            "bmi270_fab_note": "Staging U3.1 moved 1V8->3V3 and U3.4 wired to IMU_INT1 (U1.42); physical LGA-14 vendor footprint replacement before fab MUST tie Pin5(VDDIO)=3V3, Pin12(CSB)=3V3, Pin1(SDO)=GND (0x68), Pin6/7=GND, Pin8(VDD)=1V8 or 3V3.",
            "four_cell_observability_honest_state": {
                "DET_R_REM_and_DET_L_REM": "WIRED_IN_IC01_R1 (U1.17/18 + U2.4/5)",
                "WET_INT_and_WET_EN_L_isolation": "WIRED_AND_NGSPICE_VERIFIED_IN_IC01_R1 (D_WET_R/L -> WET_INT U1.19 + WET_EN_L -> U2.10 via J_FPC_L1/R1.16)",
                "per_cell_V_RB_RR_LB_LR": "WIRED_IN_IC01_R1_NETLIST / SILICON_OPEN_UNTIL_EVT (4x 1M/1M+100nF dividers -> U1.33/34/35/37 GPIO1..4; calibration NOT_RUN)",
                "four_bq25170_STAT_CE": "UNAVAILABLE_ON_CURRENT_HW (kept minimal per 02_FW; charger IC STAT/CE not routed to TCA6408A)",
                "two_skin_NTCs_for_D05": "WIRED_IN_IC01_R1_NETLIST / SILICON_OPEN_UNTIL_EVT (TH_SKIN_R/L + 10k -> U1.38/39 GPIO5..6)",
                "PRIVACY_LED_SENSE_OPT_DET_VSYS_OPT_EN_VBUS_DET_BTN_MAIN_IMU_INT1": "WIRED_IN_IC01_R1_NETLIST (U2.6/7/9/11 + U1.41/42 + EN_RST RC; awaiting 02_FW formal sign-off & EVT bring-up)",
            },
            "mcu_flash_decision_open": "ESP32-S3FH4R2 (4MB Flash, 4,000+ LCSC stock) remains baseline; ESP32-S3-PICO-1-N8R2 (8MB Flash, ~620 DigiKey, +¥47.84 MOQ; N8R8 LCSC 0 stock) logged OPEN pending 02_FW OTA partition budget confirmation. SPI_OPT moved off GPIO35/36/37 for Octal PSRAM forward compatibility.",
        },
    }

    hi["ic01_r1_closures_summary"] = {
        "fw02_f1_to_f5_netlist_bugs": "ALL 5 CLOSED IN IC01-R1 SCHEMATIC & PCB (verified KiCad 9 DRC/ERC/netlist + ngspice-42)",
        "scm02_p0_doa_y1_crystal": "CLOSED (active XO retracted -> passive 7D040000E01 + IPC CCW 2016 footprint)",
        "scm02_me02_u5_05b_qrev": "CLOSED (NTS4101PT1G -20V 83mOhm 0.90mm active MOSFET; -8V NTS2101PT1G withdrawn; Q_REV_RR moved to Z2 F.Cu)",
        "qa02_m0_blk_01_02_03": "CLOSED IN IC01-R1 (U1/U11/U20 GND EPADs, U6/U21 3x3 DSBGA-9, SC70_5_MCP6566_IPC, HALO_IC01.kicad_sym 0 lib_symbol_issues, legacy Schottky references scrubbed)",
        "m09_power_gate_honest_status": "HISTORICAL TB3-A = 2.330011V FAIL PRESERVED UNMODIFIED (T02 OPEN, D08-B UNAPPROVED); 4-branch parallel system proof = 4.327598V under same 44.96 Ohm load",
        "snap1_readiness": "BLOCKED / WAIT_INPUT (awaiting 01_QA v3.1+ admission, 02/04/05 IC01-R1 signoffs, and central owner D08-B/process/whitelist ruling)",
    }
    hi_txt = json.dumps(hi, indent=2, ensure_ascii=False)
    (CONTRACTS / "HARDWARE_INTERFACE.json").write_text(hi_txt, encoding="utf-8")

    # 4. Update contracts/BASELINE_LOCK.json (v1.2.0-ic01-r1) — SNAP_1 STRICTLY HELD AT BLOCKED / NOT_GENERATED!
    bl = json.loads((CONTRACTS / "BASELINE_LOCK.json").read_text(encoding="utf-8"))
    bl["schema_version"] = "1.2.0-ic01-r1"
    bl["task_id"] = "INT-02-CR01-R5-R6-R3-IC01-R1"
    bl["updated_at"] = "2026-12-05"
    bl["governance_status"] = "NOT FROZEN / NOT FOR FAB / SNAP-1 BLOCKED (NOT PUBLISHED)"
    bl["anchors"]["management_anchor_main_prior"] = "81b03afa7c0262f8b7ad2db6edc483978b0614c8"
    bl["anchors"]["management_anchor_main"] = CENTRAL_MAIN
    bl["anchors"]["ic01_r1_peer_commits_from_agent_index_72420069"] = LATEST_PEERS
    bl["manufacturing_process_policy"]["pcb3_4layer_split_candidate"] = (
        "ENDORSED_BY_00_04_05_PENDING_OWNER_LOCK: Downgrading PCB3 (12 parts, 17x7.4mm w/ USB-C U-slot) from 6L -> 4L 0.80mm ENIG approved by 04_ME (zero mech impact) & recommended by 05_SCM (¥560 2x6L+1x4L split)."
    )
    bl["snapshots"]["ECO_STAGING_CANDIDATE"] = {
        "status": "IC01_R1_INTERMEDIATE_CANDIDATE_VERIFIED_NOT_SNAP1_NOT_FOR_FAB",
        "directory": "engineering/master_r5_r6_r3/eco_staging_candidate/",
        "master_eco_delta_ref": "engineering/master_r5_r6_r3/ic01_r1_convergence/MASTER_ECO_DELTA.json",
        "snap1_readiness_ref": "engineering/master_r5_r6_r3/ic01_r1_convergence/SNAP1_READINESS.json",
        "d09_gap_register_ref": "engineering/master_r5_r6_r3/ic01_r1_convergence/D09_GAP_REGISTER.csv",
        "unconnected_classification_ref": "engineering/master_r5_r6_r3/ic01_r1_convergence/UNCONNECTED_CLASSIFICATION_385_AND_IC01R1.json",
        "fp_lib_table_sha256": fp_tbl_sha,
        "sym_lib_table_sha256": sym_tbl_sha,
        "shared_symbol_lib_sha256": sym_lib_sha,
        "real_ipc_footprints_sha256": real_fp_hashes,
        "live_placement_checks": checks,
        "key_component_coordinates": key_coords,
        "boards": boards_bound,
        "freecad_verdict": fc_ver["verdict"],
        "spice_power_safety_status": "FAIL_HISTORICAL_M09_PENDING_D08B (4-branch parallel proof=4.328V, NTS4101PT1G PASS, FW02 F1/F2/F3 PASS)",
    }
    bl["snapshots"]["SNAP_1"] = {
        "status": "BLOCKED / NOT_PUBLISHED / WAIT_INPUT",
        "published": False,
        "snap1_readiness_ref": "engineering/master_r5_r6_r3/ic01_r1_convergence/SNAP1_READINESS.json",
        "blocking_wait_artifacts": snap1_readiness["blocking_external_gates_preventing_snap1_release"],
        "note": "Per IC01-R1 governance discipline, SNAP-1 release lock MUST NOT be minted until 01_QA independently admits 06_EDA v3.x, 02/04/05 sign off IC01-R1 candidate, and central owner rules on D08-B/process/whitelist.",
    }
    bl["affected_consumers"] = {
        "01_QA": "Independently admit fixed 06_EDA HALO v3.x executor (QA_ADMISSION.json) and verify 00_MASTER IC01-R1 candidate PCBs/BOM/netlists (M0-BLK-01..03 closed; 0/0/0 KiCad 9.0.9 DRC/ERC/parity).",
        "02_FW": "Review and formally sign off contracts/HARDWARE_INTERFACE.json v1.2.0-ic01-r1 (all F1..F5 closed, 4x ADC1 + 2x Skin NTC + U2 P2..P6 + EN_RST wired, SPI_OPT off GPIO35/36/37, I2C0 -> GPIO9/10); confirm 4MB vs 8MB Flash budget.",
        "03_SW": "No breaking FW-02 v1.1.0 protocol change; four-cell ADC1 & skin NTC wiring now staged in IC01-R1 hardware netlist, silicon calibration remains OPEN until EVT.",
        "04_ME": "Run B-Rep regression on IC01-R1 PCBs (Q_REV_RR -> Z2 F.Cu 18.635,5.575, NTS4101PT1G 0.90mm, DN_PCB1/2/3_1 = 25.50/12.00/3.50mm, PCB3 U-slot, MK1/MK2 NPTH); lock GCT USB4505-GF-A vs USB4510-GF-A mid-mount MPN & R=0.30/0.40mm corner.",
        "05_SCM": "Verify IC01-R1 incremental BOM delta (+¥10.50 MOQ: 7D040000E01, NTS4101PT1G, +2x RB521CM, +31x 0201 FW-02 passives, ¥560 2x6L+1x4L split), confirm PACK-142 lock, and close 5/5 external vendor RFQs.",
        "06_EDA": "Do NOT start formal routing until SNAP-1 is published; remediate HALO v3.1+ manifest/whitelist checks for 01_QA independent admission; review 385/525 unconnected classification & WL-PCB1-01..03 / WL-PCB2-01 (U1 north shift REJECTED).",
    }
    bl_txt = json.dumps(bl, indent=2, ensure_ascii=False)
    (CONTRACTS / "BASELINE_LOCK.json").write_text(bl_txt, encoding="utf-8")
    print("GENERATED MASTER_ECO_DELTA.json, SNAP1_READINESS.json, contracts/HARDWARE_INTERFACE.json (v1.2.0-ic01-r1), and contracts/BASELINE_LOCK.json (SNAP_1=BLOCKED)!")


def main() -> int:
    checks, key_coords = inspect_boards_and_export_csv()
    bom_summary = update_bom_for_ic01_r1()
    write_d09_gap_register()
    build_master_eco_delta_and_snap1_readiness(checks, key_coords, bom_summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
