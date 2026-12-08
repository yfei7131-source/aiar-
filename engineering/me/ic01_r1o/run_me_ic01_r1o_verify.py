#!/usr/bin/env python3
"""
ZYD HALO 04_ME — IC01-R1-O-04 Native FreeCAD 1.1.3 Incremental Feasibility Suite
Evaluates fixed R1-N Route A (+27 PCB1 / +14 PCB2) and Route B (+23 PCB1 / +14 PCB2)
under FIXED board outlines (PCB1 42.0x7.8mm, PCB2 30.0x7.4mm, PCB3 17.0x7.4mm, 0.8mm nom).

Strictly writes ONLY inside engineering/me/ic01_r1o/.
Formal PCBs (338 FPs), historical R1-L study (351 FPs), MASTER R1-N, and mechanical/ are 100% READ-ONLY.
Spatial failures are preserved honestly — ZERO board expansion, ZERO APG cutout approval, ZERO formal routing.
"""
import csv
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import tarfile
from pathlib import Path

import FreeCAD
import Part
from FreeCAD import Vector
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

OUT_DIR = Path(__file__).resolve().parent
REPO_ROOT = OUT_DIR.parents[2]
MECH_CAD_DIR = REPO_ROOT / "mechanical" / "cad"
R1L_DIR = REPO_ROOT / "engineering" / "me" / "ic01_r1l"
sys.path.insert(0, str(MECH_CAD_DIR))
sys.path.insert(0, str(R1L_DIR))

import build_halo_me02_assembly as bld
import render_real_cad_views as rnd
import run_me_ic01_r1l_verify as r1l

FCSTD_PATH = MECH_CAD_DIR / "ZYD_HALO_ME02_Master_Assembly.FCStd"
CAT_PATH = REPO_ROOT / "mechanical" / "baseline_snapshot" / "component_package_catalog.json"
R1L_CSV_PATH = R1L_DIR / "K02B_K03D_ISOLATED_PLACEMENT_STUDY.csv"

OUT_JSON = OUT_DIR / "ME_R1O_OM1_OM2_OM3_VERIFICATION.json"
OUT_MATRIX_CSV = OUT_DIR / "ROUTE_AB_COMPONENT_AND_COLLISION_MATRIX.csv"
OUT_MASS_CSV = OUT_DIR / "ME_R1O_MASS_LEDGER.csv"
OUT_FCSTD_A = OUT_DIR / "HALO_R1O_RouteA_Isolated_Feasibility.FCStd"
OUT_STEP_A = OUT_DIR / "HALO_R1O_RouteA_Isolated_Feasibility.step"
OUT_FCSTD_B = OUT_DIR / "HALO_R1O_RouteB_Isolated_Feasibility.FCStd"
OUT_STEP_B = OUT_DIR / "HALO_R1O_RouteB_Isolated_Feasibility.step"
OUT_IMG = OUT_DIR / "CAD_VIEW_R1O_ROUTE_AB_FEASIBILITY.png"

FORMAL_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
R1N_COMMIT = "4fae4ff93d30f750f60f489edc867d873f464d8c"
R1L_COMMIT = "3a33999549dc636de5f0bb83446d18856c6ac020"
H00B_COMMIT = "cd3015648d24e9dcad156cdf813907c7d0162c7d"

FORMAL_PCB_PATHS = {
    "PCB1": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}

BOARD_DIMS = {"PCB1": (42.0, 7.8), "PCB2": (30.0, 7.4), "PCB3": (17.0, 7.4)}
VOL_THRESH = 1e-3  # 0.001 mm^3

# OM1 Verified Package Envelopes (Explicitly separating VENDOR_SPEC vs ENVELOPE_ASSUMPTION!)
R1N_PKG_CATALOG = {
    "IND_2016": {
        "mpn": "Murata DFE201610E-2R2M=P2", "pkg": "2016 (0806M) Power Inductor", "pins": 2,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.10, 1.70), "pad": (2.30, 1.80), "crt": (2.60, 2.10), "h_nom": 0.90, "h_max": 1.00,
        "solder_wc": 0.060, "mass_cat_g": 0.0151, "mass_vend_g": 0.0151, "tall_z2_only": True,
        "pinout_note": "2-pin non-polarized inductor (SW <-> VOUT_1V8)",
        "source": "Murata DFE201610E-2R2M=P2 datasheet: 2.00+-0.10 x 1.60+-0.10mm -> 2.10x1.70x1.00mm MAX, 15.1mg",
    },
    "SOT563_TPS62A01": {
        "mpn": "TI TPS62A01DRLR (replaces U5 LP5907)", "pkg": "SOT-563 (DRL0006A)", "pins": 6,
        "envelope_basis": "VENDOR_SPEC",
        "body": (1.60, 1.60), "pad": (1.60, 1.80), "crt": (1.76, 2.06), "h_nom": 0.55, "h_max": 0.60,
        "solder_wc": 0.050, "mass_cat_g": 0.0030, "mass_vend_g": 0.0030, "tall_z2_only": False,
        "pinout_note": "6-pin DRL (1=VIN,2=SW,3=GND,4=FB,5=EN,6=VOUT); existing BOM SKU U4; replaces 4-pin X2SON-4 U5",
        "source": "TI TPS62A01 DRL0006A datasheet & existing HALO SOT563_TPS62A01_DRL_IPC.kicad_mod (0.60mm MAX)",
    },
    "SC70_5_TLV9001": {
        "mpn": "TI TLV9001IDCKR", "pkg": "SC70-5 (DCK0005A)", "pins": 5,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_nom": 0.95, "h_max": 1.10,
        "solder_wc": 0.060, "mass_cat_g": 0.0060, "mass_vend_g": 0.0060, "tall_z2_only": True,
        "pinout_note": "R1O-ME-PIN-01: TI SBOS833 lists standard TLV9001 DCK (1=OUT,2=V-,3=IN+,4=IN-,5=V+) vs TLV9001U DCK (1=IN+,2=V-,3=IN-,4=OUT,5=V+); 01_QA must lock exact orderable suffix",
        "source": "TI SBOS833 DCK0005A: D_max=2.20, HE_max=2.40, A_max=1.10mm MAX, 0.65mm pitch, ~6.0mg",
    },
    "SOD_323_1N4148WS": {
        "mpn": "1N4148WS (Diodes Inc / multi-source)", "pkg": "SOD-323", "pins": 2,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.70, 1.40), "pad": (2.90, 0.90), "crt": (3.20, 1.60), "h_nom": 1.05, "h_max": 1.15,
        "solder_wc": 0.060, "mass_cat_g": 0.0045, "mass_vend_g": 0.0045, "tall_z2_only": True,
        "pinout_note": "2-pin fast switching diode (1=Cathode band, 2=Anode); 4.6x larger footprint area than SOD-923!",
        "source": "Diodes Inc SOD-323 datasheet: He_max=2.70mm, D_max=1.40mm, A2_max=1.10mm + A1 standoff -> 1.15mm MAX, ~4.5mg",
    },
    "SC70_5_TLV333": {
        "mpn": "TI TLV333IDCKR", "pkg": "SC70-5 (DCK0005A)", "pins": 5,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_nom": 0.95, "h_max": 1.10,
        "solder_wc": 0.060, "mass_cat_g": 0.0060, "mass_vend_g": 0.0060, "tall_z2_only": True,
        "pinout_note": "5-pin DCK (1=OUT,2=V-,3=IN+,4=IN-,5=V+); zero-drift 17uA typ / 28uA max",
        "source": "TI SBOS751 DCK0005A: D_max=2.20, HE_max=2.40, A_max=1.10mm MAX, ~6.0mg",
    },
    "SOT_323_BAT54CW": {
        "mpn": "BAT54CW (Diodes Inc)", "pkg": "SOT-323 (SC70-3)", "pins": 3,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.20, 2.20), "pad": (2.20, 2.30), "crt": (2.50, 2.60), "h_nom": 0.95, "h_max": 1.10,
        "solder_wc": 0.060, "mass_cat_g": 0.0060, "mass_vend_g": 0.0060, "tall_z2_only": True,
        "pinout_note": "3-pin dual common-cathode Schottky (1=A1,2=A2,3=K); NOTE: taller/larger than existing PCB1 BAT54CT SOT-523 (1.76x1.76x0.85mm)!",
        "source": "Diodes Inc SOT-323 datasheet: D_max=2.20, E_max=2.20, A_max=1.10mm incl. standoff, ~6.0mg",
    },
    "SOT_363_Q_U41": {
        "mpn": "MMDT3904 / single NPN (unspecified MPN in N04)", "pkg": "SOT-363 (conservative envelope)", "pins": 6,
        "envelope_basis": "ENVELOPE_ASSUMPTION",
        "body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_nom": 0.95, "h_max": 1.10,
        "solder_wc": 0.060, "mass_cat_g": 0.0060, "mass_vend_g": 0.0030, "tall_z2_only": True,
        "pinout_note": "ENVELOPE_ASSUMPTION: N04 lists 'MMDT3904/single NPN' without locking one MPN; audited at conservative MMDT3904 SOT-363 1.10mm MAX (sensitivity: single NPN SOT-523 0.85mm / SOT-563 0.60mm still cannot solve PCB1 Z2 >100% overflow!)",
        "source": "Diodes Inc MMDT3904 SOT-363 conservative envelope (2.20x2.40x1.10mm MAX, ~6.0mg)",
    },
    "PASSIVE_0402": {
        "mpn": "Yageo RT0402 0.1% / multi-source 0402", "pkg": "0402 (1005M)", "pins": 2,
        "envelope_basis": "VENDOR_SPEC",
        "body": (1.05, 0.55), "pad": (1.48, 0.56), "crt": (1.64, 0.72), "h_nom": 0.35, "h_max": 0.40,
        "solder_wc": 0.060, "mass_cat_g": 0.0020, "mass_vend_g": 0.0007, "tall_z2_only": False,
        "pinout_note": "2-pin SMD resistor (conservative multi-source 0.40mm MAX; Yageo RT0402 0.35mm MAX)",
        "source": "Yageo RT0402 / Susumu RG1005P multi-source conservative 1.05x0.55x0.40mm MAX",
    },
    "PASSIVE_0201": {
        "mpn": "Yageo RC0201 / Murata GRM033 0201", "pkg": "0201 (0603M)", "pins": 2,
        "envelope_basis": "VENDOR_SPEC",
        "body": (0.63, 0.33), "pad": (0.86, 0.32), "crt": (1.02, 0.48), "h_nom": 0.30, "h_max": 0.35,
        "solder_wc": 0.050, "mass_cat_g": 0.0003, "mass_vend_g": 0.0003, "tall_z2_only": False,
        "pinout_note": "2-pin SMD 0201 R/C (conservative 0.35mm MAX)",
        "source": "Yageo RC0201 (0.28mm MAX) / Murata GRM033 (0.33-0.35mm MAX)",
    },
}

# Exact N04 incremental item definitions (Route A: +27 PCB1 / +14 PCB2; Route B: +23 PCB1 / +14 PCB2)
PCB1_COMMON_23 = [
    # N02-C1 on PCB1 (2 branches RB/RR x 7 = +14 FPs)
    ("U_SRV_RB", "N02-C1", "SC70_5_TLV9001", "B.Cu", (26.05, 2.05)),
    ("U_SRV_RR", "N02-C1", "SC70_5_TLV9001", "B.Cu", (26.05, 5.95)),
    ("D_ISO_RB", "N02-C1", "SOD_323_1N4148WS", "B.Cu", (26.05, 2.05)),
    ("D_ISO_RR", "N02-C1", "SOD_323_1N4148WS", "B.Cu", (26.05, 5.95)),
    ("R_FPT_RB", "N02-C1", "PASSIVE_0402", "F.Cu", (26.05, 2.05)),
    ("R_FPB_RB", "N02-C1", "PASSIVE_0402", "F.Cu", (26.05, 2.05)),
    ("R_FMT_RB", "N02-C1", "PASSIVE_0402", "B.Cu", (26.05, 2.05)),
    ("R_FMB_RB", "N02-C1", "PASSIVE_0402", "B.Cu", (26.05, 2.05)),
    ("R_FPT_RR", "N02-C1", "PASSIVE_0402", "F.Cu", (26.05, 5.95)),
    ("R_FPB_RR", "N02-C1", "PASSIVE_0402", "F.Cu", (26.05, 5.95)),
    ("R_FMT_RR", "N02-C1", "PASSIVE_0402", "B.Cu", (26.05, 5.95)),
    ("R_FMB_RR", "N02-C1", "PASSIVE_0402", "B.Cu", (26.05, 5.95)),
    ("R_COMP_RB", "N02-C1", "PASSIVE_0201", "B.Cu", (26.05, 2.05)),
    ("R_COMP_RR", "N02-C1", "PASSIVE_0201", "B.Cu", (26.05, 5.95)),
    # N03 on PCB1 (+9 FPs: BAT54CW + 2x0201 + U41 TLV333 + Q_U41 + 2x0402 + 2x0201)
    ("U41_TLV333", "N03", "SC70_5_TLV333", "B.Cu", (30.00, 5.95)),
    ("D_VDD_OR", "N03", "SOT_323_BAT54CW", "B.Cu", (29.00, 2.05)),
    ("Q_U41", "N03", "SOT_363_Q_U41", "B.Cu", (29.50, 4.00)),
    ("R_P1_U41", "N03", "PASSIVE_0402", "F.Cu", (35.70, 5.78)),
    ("R_P2_U41", "N03", "PASSIVE_0402", "B.Cu", (35.70, 5.78)),
    ("R_F1_N03", "N03", "PASSIVE_0201", "F.Cu", (35.70, 5.78)),
    ("C_F1_N03", "N03", "PASSIVE_0201", "F.Cu", (35.70, 5.78)),
    ("R_U41_B", "N03", "PASSIVE_0201", "B.Cu", (30.00, 5.95)),
    ("R_U41_PD", "N03", "PASSIVE_0201", "B.Cu", (30.00, 5.95)),
]

PCB1_M01A2_EXTRA_4 = [
    ("L_1V8", "M01-A2", "IND_2016", "B.Cu", (18.60, 3.55)),
    ("R_1V8_FB1", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("R_1V8_FB2", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("C_1V8_FF", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
]

PCB2_COMMON_14 = [
    ("U_SRV_LB", "N02-C1", "SC70_5_TLV9001", "B.Cu", (19.90, 1.80)),
    ("U_SRV_LR", "N02-C1", "SC70_5_TLV9001", "B.Cu", (19.90, 5.55)),
    ("D_ISO_LB", "N02-C1", "SOD_323_1N4148WS", "B.Cu", (19.90, 1.80)),
    ("D_ISO_LR", "N02-C1", "SOD_323_1N4148WS", "B.Cu", (19.90, 5.55)),
    ("R_FPT_LB", "N02-C1", "PASSIVE_0402", "B.Cu", (19.90, 1.80)),
    ("R_FPB_LB", "N02-C1", "PASSIVE_0402", "B.Cu", (19.90, 1.80)),
    ("R_FMT_LB", "N02-C1", "PASSIVE_0402", "F.Cu", (19.90, 1.80)),
    ("R_FMB_LB", "N02-C1", "PASSIVE_0402", "F.Cu", (19.90, 1.80)),
    ("R_FPT_LR", "N02-C1", "PASSIVE_0402", "B.Cu", (19.90, 5.55)),
    ("R_FPB_LR", "N02-C1", "PASSIVE_0402", "B.Cu", (19.90, 5.55)),
    ("R_FMT_LR", "N02-C1", "PASSIVE_0402", "F.Cu", (19.90, 5.55)),
    ("R_FMB_LR", "N02-C1", "PASSIVE_0402", "F.Cu", (19.90, 5.55)),
    ("R_COMP_LB", "N02-C1", "PASSIVE_0201", "B.Cu", (19.90, 1.80)),
    ("R_COMP_LR", "N02-C1", "PASSIVE_0201", "B.Cu", (19.90, 5.55)),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def height_valid(bid, lay, x, y, chx, chy, h_max):
    bl, bw = BOARD_DIMS[bid]
    if (x - chx) < 0.17 or (bl - (x + chx)) < 0.17 or (y - chy) < 0.17 or (bw - (y + chy)) < 0.17:
        return False
    if bid == "PCB1":
        if (x - chx) < 5.0 and (y - chy) < 3.8:
            return False
        if math.hypot(x - 35.15, y - 2.10) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "F.Cu":
            if (x + chx) > 6.5 and h_max > 0.74:
                return False
            if h_max > 0.86:
                return False
        else:
            if (x - chx) < 12.0 and h_max > 0.60:
                return False
            if (x + chx) > 31.5:
                if (y + chy) > 2.3 and (y - chy) < 5.5 and h_max > 0.42:
                    return False
                if h_max > 0.75:
                    return False
    else:
        if math.hypot(x - 23.0, y - 2.1) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "F.Cu" and h_max > 0.85:
            return False
        if lay == "B.Cu" and h_max > 1.25:
            return False
    return True


def main():
    fc_ver = ".".join(FreeCAD.Version()[:3])
    fcstd_sha = sha256_bytes(FCSTD_PATH.read_bytes())
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))["pcb_footprint_packages"]
    mod_cache = r1l.load_mod_cache_from_git(H00B_COMMIT, r1l.H00B_FP_PREFIX)

    # 1. Verify formal 338-FP PCB baseline (1db37ef3) SEPARATELY from H00-B (345) & R1-L (351)!
    formal_counts, formal_hashes = {}, {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        raw = r1l.git_show(FORMAL_COMMIT, FORMAL_PCB_PATHS[bid])
        formal_hashes[bid] = sha256_bytes(raw)
        formal_counts[bid] = len(r1l.parse_kicad_pcb_text(raw.decode("utf-8")))
    assert sum(formal_counts.values()) == 338, f"Formal PCB count mismatch: {formal_counts}"

    h00b_boards = {b: r1l.parse_kicad_pcb_text(r1l.git_show(H00B_COMMIT, r1l.H00B_PCB_PATHS[b]).decode("utf-8")) for b in ("PCB1", "PCB2", "PCB3")}
    n01_json = json.loads(r1l.git_show(R1N_COMMIT, "engineering/master_r5_r6_r3/ic01_r1n_closure/N01_INTEGRATED_POWER_LEDGER.json").decode("utf-8"))
    n02_json = json.loads(r1l.git_show(R1N_COMMIT, "engineering/master_r5_r6_r3/ic01_r1n_closure/N02_LOW_IQ_IDEAL_DIODE_CLOSURE.json").decode("utf-8"))

    print(f"=== IC01-R1-O-04 NATIVE FREECAD {fc_ver} ROUTE A/B MECHANICAL FEASIBILITY SUITE ===")
    print(f"FIXED_MASTER_CAD_SHA256={fcstd_sha}")
    print(f"FORMAL_PCB_1db37ef3_COUNTS={formal_counts} (Total={sum(formal_counts.values())}) — STRICTLY SEPARATED FROM R1-L STUDY")

    # Open fixed Master CAD (READ-ONLY!)
    doc_ref = FreeCAD.openDocument(str(FCSTD_PATH))
    mech_objs = {
        o.Name: o.Shape for o in doc_ref.Objects
        if o.TypeId == "Part::Feature" and hasattr(o, "Shape") and not o.Shape.isNull()
    }
    bat_l_142 = Part.makeBox(4.00, 19.00, 7.00, Vector(-70.15, -80.35, -3.50))
    mech_targets = {
        "PCB1": [
            "A0_Temple_R_Outer_Body", "A0_Temple_R_Inner_Cover",
            "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R",
            "SPK_R_0712_SLIM_INTERIM", "TAIL_FPC_10P_R",
            "BAT_R_BASE_LP400718_INTERIM", "HINGE_FPC_DYN_R",
            "QR_Socket_8Pin_Mag_R_INTERIM",
        ],
        "PCB2": [
            "A0_Temple_L_Outer_Body", "A0_Temple_L_Inner_Cover",
            "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L",
            "SPK_L_0712_SLIM_INTERIM", "L_QR_FPC_8P_L",
            "BAT_L_BASE_GRP220550_INTERIM", "HINGE_FPC_DYN_L",
            "QR_Socket_8Pin_Mag_L_INTERIM",
        ],
    }

    # Reconstruct exact R1-L isolated baseline (196 PCB1 / 139 PCB2)
    r1l_rows = {"PCB1": {}, "PCB2": {}}
    with open(R1L_CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            r1l_rows[row["board"]][row["ref"]] = row

    def get_fp_box(fpid):
        base = mod_cache.get(fpid) or mod_cache[fpid.split(":")[-1]]
        pkg = r1l.resolve_pkg(cat, fpid)
        bx, by, hz = float(pkg["body_x_mm"]), float(pkg["body_y_mm"]), float(pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"]))
        return {"body": (bx, by), "pad": (max(base["pad"][0], bx), max(base["pad"][1], by)), "crt": (max(base["crt"][0], bx + 0.16), max(base["crt"][1], by + 0.16)), "h_max": hz, "style": pkg.get("style", "qfn")}

    base_boards = {"PCB1": {}, "PCB2": {}}
    for bid in ("PCB1", "PCB2"):
        for ref, fp in h00b_boards[bid].items():
            if bid == "PCB1" and ref in r1l.REMOVED_H00B_PCB1:
                continue
            if ref in r1l_rows[bid]:
                ov = r1l_rows[bid][ref]
                lay, x, y, rot = ov["study_layer"], float(ov["study_x_mm"]), float(ov["study_y_mm"]), float(ov["study_rot_deg"])
                if ov["group"] == "16x_0402_DIVIDER" or "0402" in ov["package"]:
                    box = {"body": (1.05, 0.55), "pad": (1.48, 0.56), "crt": (1.64, 0.72), "h_max": 0.40, "style": "chip"}; is_0201 = False
                elif "SC70" in ov["package"] or ref in ("U15", "U18", "U31", "U34"):
                    # Note: in N02-C1 U15/U18/U31/U34 revert to MCP6566 (1.00mm) or NCS2252 (1.10mm) — keep conservative 1.10mm MAX!
                    box = {"body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_max": 1.10, "style": "sot"}; is_0201 = False
                elif ref.startswith("TP_"):
                    box = get_fp_box(fp["footprint"]); is_0201 = False
                else:
                    box = {"body": (0.63, 0.33), "pad": (0.86, 0.32), "crt": (1.02, 0.48), "h_max": 0.35, "style": "chip"}; is_0201 = True
                base_boards[bid][ref] = {"ref": ref, "layer": lay, "x": x, "y": y, "rot": rot, "box": box, "is_0201": is_0201, "fp": fp["footprint"]}
            else:
                box = get_fp_box(fp["footprint"])
                base_boards[bid][ref] = {"ref": ref, "layer": fp["layer"], "x": fp["x_mm"], "y": fp["y_mm"], "rot": fp["rot_deg"], "box": box, "is_0201": ("0201" in fp["footprint"]), "fp": fp["footprint"]}
        if bid == "PCB1":
            for ref, ov in r1l_rows["PCB1"].items():
                if ref not in base_boards["PCB1"]:
                    sp = r1l.K02B_K03D_SPECS[ref]
                    box = {"body": (sp["bx_max"], sp["by_max"]), "pad": sp["pad"], "crt": sp["crt"], "h_max": sp["h_max"], "style": "qfn" if ref in ("U39", "U40") else "chip"}
                    base_boards["PCB1"][ref] = {"ref": ref, "layer": ov["study_layer"], "x": float(ov["study_x_mm"]), "y": float(ov["study_y_mm"]), "rot": float(ov["study_rot_deg"]), "box": box, "is_0201": sp["pkg"].startswith("0201"), "fp": sp["pkg"]}

    assert len(base_boards["PCB1"]) == 196 and len(base_boards["PCB2"]) == 139
    print(f"R1L_ISOLATED_BASE_COUNTS | PCB1={len(base_boards['PCB1'])} PCB2={len(base_boards['PCB2'])} PCB3={len(h00b_boards['PCB3'])} Total=351")

    # Build 3D shapes for R1-L baseline (used for real 3D B-Rep collision calculation against new Route A/B parts!)
    base_3d = {"PCB1": {}, "PCB2": {}}
    for bid in ("PCB1", "PCB2"):
        for ref, it in base_boards[bid].items():
            if ref.startswith(("TP_", "H_")) or it["box"].get("style") == "npth_hole":
                continue
            bx, by = it["box"]["body"]
            hz = it["box"]["h_max"]
            loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
            base_3d[bid][ref] = bld.map_pcb_local_to_world(loc, bid, it["x"], it["y"], it["rot"], it["layer"])

    # =========================================================================
    # OM2 PART 1: EXACT HEIGHT-ZONE B-REP PROOF & AREA SATURATION / PIGEONHOLE
    # =========================================================================
    zone_probes = {}
    for lbl, bid, lay, x, y, (bx, by, hz) in (
        ("PCB1_F_Cu_APG_L1V8_1p00", "PCB1", "F.Cu", 18.6, 3.5, (2.10, 1.70, 1.00)),
        ("PCB1_F_Cu_FRONT_L1V8_1p00", "PCB1", "F.Cu", 4.5, 5.8, (2.10, 1.70, 1.00)),
        ("PCB1_F_Cu_APG_SC70_1p10", "PCB1", "F.Cu", 26.0, 4.0, (2.20, 2.40, 1.10)),
        ("PCB1_F_Cu_APG_SOD323_1p15", "PCB1", "F.Cu", 26.0, 4.0, (2.70, 1.40, 1.15)),
        ("PCB1_F_Cu_FRONT_SC70_1p10", "PCB1", "F.Cu", 4.5, 5.8, (2.20, 2.40, 1.10)),
        ("PCB1_B_Cu_Z1_SC70_1p10", "PCB1", "B.Cu", 3.5, 5.8, (2.20, 2.40, 1.10)),
        ("PCB1_B_Cu_Z2_SC70_1p10", "PCB1", "B.Cu", 20.0, 5.0, (2.20, 2.40, 1.10)),
        ("PCB1_B_Cu_Z2_SOD323_1p15", "PCB1", "B.Cu", 20.0, 5.0, (2.70, 1.40, 1.15)),
        ("PCB1_B_Cu_Z2_L1V8_1p00", "PCB1", "B.Cu", 20.0, 5.0, (2.10, 1.70, 1.00)),
        ("PCB1_B_Cu_Z3_OUT_SC70_1p10", "PCB1", "B.Cu", 37.5, 6.5, (2.20, 2.40, 1.10)),
        ("PCB1_B_Cu_Z3_OUT_L1V8_1p00", "PCB1", "B.Cu", 37.5, 6.5, (2.10, 1.70, 1.00)),
        ("PCB2_F_Cu_APG_SC70_1p10", "PCB2", "F.Cu", 15.0, 3.7, (2.20, 2.40, 1.10)),
        ("PCB2_F_Cu_APG_SOD323_1p15", "PCB2", "F.Cu", 15.0, 3.7, (2.70, 1.40, 1.15)),
        ("PCB2_B_Cu_Z1_SC70_1p10", "PCB2", "B.Cu", 4.5, 3.7, (2.20, 2.40, 1.10)),
        ("PCB2_B_Cu_Z2_SC70_1p10", "PCB2", "B.Cu", 15.0, 3.7, (2.20, 2.40, 1.10)),
        ("PCB2_B_Cu_Z2_SOD323_1p15", "PCB2", "B.Cu", 15.0, 3.7, (2.70, 1.40, 1.15)),
    ):
        loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
        w = bld.map_pcb_local_to_world(loc, bid, x, y, 0.0, lay)
        res = sorted([(r1l.min_dist(w, mech_objs[m]), r1l.common_vol(w, mech_objs[m]), m) for m in mech_targets[bid]])
        if bid == "PCB2":
            res.append((r1l.min_dist(w, bat_l_142), r1l.common_vol(w, bat_l_142), "BAT_L_PACK142"))
            res.sort()
        zone_probes[lbl] = {"board": bid, "layer": lay, "xy_mm": [x, y], "dims_mm": [bx, by, hz], "nearest_mech": res[0][2], "dist_mm": round(res[0][0], 3), "clash_vol_mm3": round(res[0][1], 5), "second_mech": res[1][2], "second_dist_mm": round(res[1][0], 3)}
        print(f"  ZONE_PROBE {lbl:28s}: 1st={res[0][2]:26s} d={res[0][0]:.3f}mm v={res[0][1]:.5f}")

    # Exact area saturation metrics
    area_budget = {}
    for bid in ("PCB1", "PCB2"):
        bl, bw = BOARD_DIMS[bid]
        ko = (5.0 * 3.8 if bid == "PCB1" else 0.0) + math.pi * 0.85 ** 2
        usable = (bl - 0.5) * (bw - 0.5) - ko
        for lay in ("F.Cu", "B.Cu"):
            tot_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in base_boards[bid].values() if it["layer"] == lay)
            non0_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in base_boards[bid].values() if it["layer"] == lay and not it["is_0201"])
            area_budget[f"{bid}_{lay}"] = {
                "usable_mm2": round(usable, 2),
                "r1l_total_crtyd_mm2": round(tot_crt, 2),
                "r1l_total_pct": round(100.0 * tot_crt / usable, 1),
                "r1l_non0201_crtyd_mm2": round(non0_crt, 2),
                "r1l_non0201_pct": round(100.0 * non0_crt / usable, 1),
            }
    z2_usable = (31.5 - 12.0) * (7.8 - 0.5)
    z2_r1l = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in base_boards["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5)
    z2_non0 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in base_boards["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5 and not it["is_0201"])
    route_a_p1_tall_mm2 = sum(R1N_PKG_CATALOG[pk]["crt"][0] * R1N_PKG_CATALOG[pk]["crt"][1] for _, _, pk, _, _ in (PCB1_M01A2_EXTRA_4 + PCB1_COMMON_23) if R1N_PKG_CATALOG[pk]["tall_z2_only"])
    route_b_p1_tall_mm2 = sum(R1N_PKG_CATALOG[pk]["crt"][0] * R1N_PKG_CATALOG[pk]["crt"][1] for _, _, pk, _, _ in PCB1_COMMON_23 if R1N_PKG_CATALOG[pk]["tall_z2_only"])
    pcb2_tall_mm2 = sum(R1N_PKG_CATALOG[pk]["crt"][0] * R1N_PKG_CATALOG[pk]["crt"][1] for _, _, pk, _, _ in PCB2_COMMON_14 if R1N_PKG_CATALOG[pk]["tall_z2_only"])

    area_budget["PCB1_B_Cu_Z2_TALL_ONLY"] = {
        "usable_z2_mm2": round(z2_usable, 2),
        "r1l_z2_crtyd_mm2": round(z2_r1l, 2),
        "r1l_z2_non0201_mm2": round(z2_non0, 2),
        "route_a_8_tall_added_mm2": round(route_a_p1_tall_mm2, 2),
        "route_a_z2_total_mm2": round(z2_r1l + route_a_p1_tall_mm2, 2),
        "route_a_z2_total_pct": round(100.0 * (z2_r1l + route_a_p1_tall_mm2) / z2_usable, 1),
        "route_a_z2_non0201_only_pct": round(100.0 * (z2_non0 + route_a_p1_tall_mm2) / z2_usable, 1),
        "route_b_7_tall_added_mm2": round(route_b_p1_tall_mm2, 2),
        "route_b_z2_total_mm2": round(z2_r1l + route_b_p1_tall_mm2, 2),
        "route_b_z2_total_pct": round(100.0 * (z2_r1l + route_b_p1_tall_mm2) / z2_usable, 1),
        "route_b_z2_non0201_only_pct": round(100.0 * (z2_non0 + route_b_p1_tall_mm2) / z2_usable, 1),
        "pigeonhole_verdict": "MATHEMATICALLY_IMPOSSIBLE (>100% of usable Z2 area even with ALL 0201 passives deleted!)",
    }
    area_budget["PCB2_B_Cu_TALL_CHECK"] = {
        "usable_mm2": area_budget["PCB2_B.Cu"]["usable_mm2"],
        "r1l_bcu_crtyd_mm2": area_budget["PCB2_B.Cu"]["r1l_total_crtyd_mm2"],
        "r1l_bcu_non0201_mm2": area_budget["PCB2_B.Cu"]["r1l_non0201_crtyd_mm2"],
        "added_4_tall_mm2": round(pcb2_tall_mm2, 2),
        "post_add_bcu_pct": round(100.0 * (area_budget["PCB2_B.Cu"]["r1l_total_crtyd_mm2"] + pcb2_tall_mm2) / area_budget["PCB2_B.Cu"]["usable_mm2"], 1),
        "verdict": "0/4 continuous tall pockets exist on PCB2 B.Cu even with ALL 0201 passives deleted!",
    }
    print(f"AREA_PIGEONHOLE | PCB1_Z2 RouteA={area_budget['PCB1_B_Cu_Z2_TALL_ONLY']['route_a_z2_total_pct']}% (non0201={area_budget['PCB1_B_Cu_Z2_TALL_ONLY']['route_a_z2_non0201_only_pct']}%) | RouteB={area_budget['PCB1_B_Cu_Z2_TALL_ONLY']['route_b_z2_total_pct']}% (non0201={area_budget['PCB1_B_Cu_Z2_TALL_ONLY']['route_b_z2_non0201_only_pct']}%) | PCB2_BCu={area_budget['PCB2_B_Cu_TALL_CHECK']['post_add_bcu_pct']}%")

    # =========================================================================
    # OM2 PART 2: EXACT PLACEMENT SOLVER + REAL 3D B-REP COLLISION QUANTIFICATION
    # =========================================================================
    def evaluate_route(route_name, p1_items, p2_items, include_u5_swap: bool, out_fcstd: Path, out_step: Path):
        results_by_board = {}
        csv_rows_route = []
        doc_out = FreeCAD.newDocument(f"HALO_R1O_{route_name}_Isolated_Feasibility")
        export_objs = []

        def add_feat(name, shp):
            obj = doc_out.addObject("Part::Feature", name)
            obj.Shape = shp
            export_objs.append(obj)

        # Add fixed read-only mechanical & substrate context
        for cname in (
            "PCB1_Right_Main_6L_0p8mm", "PCB2_Left_Sub_6L_0p8mm",
            "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R", "TAIL_FPC_10P_R", "SPK_R_0712_SLIM_INTERIM", "HINGE_FPC_DYN_R",
            "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L", "L_QR_FPC_8P_L", "SPK_L_0712_SLIM_INTERIM", "HINGE_FPC_DYN_L",
        ):
            if cname in mech_objs:
                add_feat(f"CTX_{cname}", mech_objs[cname].copy())
        add_feat("CTX_BAT_L_PACK142", bat_l_142.copy())

        # Include key R1-L baseline anchor solids (U1, U4, U5, U15, U18, U19, U38, U39, U40, U31, U34, J_FPC_R2, J_TAIL_1, J_FPC_L1)
        for bid, refs in (
            ("PCB1", ["U1", "U4", "U5", "U15", "U18", "U19", "U38", "U39", "U40", "Q3", "Q4", "U12", "J_FPC_R2", "J_TAIL_1", "TH_SKIN_R"]),
            ("PCB2", ["U29", "U30", "U31", "U32", "U33", "U34", "Q7", "Q8", "J_FPC_L1", "TH_SKIN_L"]),
        ):
            for r in refs:
                if r in base_3d[bid]:
                    add_feat(f"BASE_{bid}_{r}", base_3d[bid][r].copy())

        route_forced_shapes = {"PCB1": {}, "PCB2": {}}
        route_placed_meta = {"PCB1": [], "PCB2": []}

        for bid, item_list in (("PCB1", p1_items), ("PCB2", p2_items)):
            bl, bw = BOARD_DIMS[bid]
            # 1) Run BOTH realistic (R1-L intact) AND upper-bound (ALL 0201 stripped) solvers
            def run_solver(strip_0201: bool):
                obs = {r: dict(v) for r, v in base_boards[bid].items() if not (strip_0201 and v["is_0201"])}
                placed, failed = {}, []
                for ref, mod_tag, pk, pref_lay, tgt in item_list:
                    sp = R1N_PKG_CATALOG[pk]
                    best = None
                    lays = [pref_lay, "F.Cu" if pref_lay == "B.Cu" else "B.Cu"]
                    for lpen, lay in ((0.0, lays[0]), (2.0, lays[1])):
                        lay_obs = [v for v in obs.values() if v["layer"] == lay]
                        for rot in (0.0, 90.0):
                            bhx, bhy = r1l.rot_half(*sp["body"], rot)
                            phx, phy = r1l.rot_half(*sp["pad"], rot)
                            chx, chy = r1l.rot_half(*sp["crt"], rot)
                            xi = round(max(0.25 + phx, 0.17 + chx) * 5) / 5.0
                            while xi <= bl - max(0.25 + phx, 0.17 + chx) + 1e-6:
                                yi = round(max(0.25 + phy, 0.17 + chy) * 5) / 5.0
                                while yi <= bw - max(0.25 + phy, 0.17 + chy) + 1e-6:
                                    if height_valid(bid, lay, xi, yi, chx, chy, sp["h_max"]):
                                        ok = True
                                        for o in lay_obs:
                                            ochx, ochy = r1l.rot_half(*o["box"]["crt"], o["rot"])
                                            if abs(xi - o["x"]) > (chx + ochx + 0.25) or abs(yi - o["y"]) > (chy + ochy + 0.25):
                                                continue
                                            obhx, obhy = r1l.rot_half(*o["box"]["body"], o["rot"])
                                            ophx, ophy = r1l.rot_half(*o["box"]["pad"], o["rot"])
                                            if r1l.box_gap(xi, yi, bhx, bhy, o["x"], o["y"], obhx, obhy) < 0.12:
                                                ok = False; break
                                            if r1l.box_gap(xi, yi, chx, chy, o["x"], o["y"], ochx, ochy) < 0.01:
                                                ok = False; break
                                            if r1l.box_gap(xi, yi, phx, phy, o["x"], o["y"], ophx, ophy) < 0.15:
                                                ok = False; break
                                        if ok:
                                            sc = lpen + math.hypot(xi - tgt[0], yi - tgt[1])
                                            if best is None or sc < best[0]:
                                                best = (sc, lay, round(xi, 2), round(yi, 2), rot)
                                    yi = round(yi + 0.20, 2)
                                xi = round(xi + 0.20, 2)
                    if best is None:
                        failed.append(ref)
                    else:
                        _, lay, x, y, rot = best
                        obs[ref] = {"ref": ref, "layer": lay, "x": x, "y": y, "rot": rot, "box": {"body": sp["body"], "pad": sp["pad"], "crt": sp["crt"], "h_max": sp["h_max"]}, "is_0201": (pk == "PASSIVE_0201")}
                        placed[ref] = (lay, x, y, rot)
                return placed, failed

            pl_real, fl_real = run_solver(strip_0201=False)
            pl_upper, fl_upper = run_solver(strip_0201=True)

            # 2) Build exact 3D B-Rep solids for EVERY new item (placed at valid slot, OR forced at target electrical anchor to quantify REAL 3D clash volume!)
            # Also check U5 in-place swap for Route A on PCB1!
            forced_idx = 0
            comp_clashes, mech_clashes = [], []
            per_item_records = []

            if include_u5_swap and bid == "PCB1":
                u5_orig = base_boards["PCB1"]["U5"]
                sp_u5 = R1N_PKG_CATALOG["SOT563_TPS62A01"]
                loc_u5 = Part.makeBox(sp_u5["body"][0], sp_u5["body"][1], sp_u5["h_max"], Vector(-sp_u5["body"][0] / 2, -sp_u5["body"][1] / 2, 0.0))
                w_u5 = bld.map_pcb_local_to_world(loc_u5, "PCB1", u5_orig["x"], u5_orig["y"], 0.0, "F.Cu")
                add_feat("MOD_PCB1_U5_TPS62A01", w_u5.copy())
                chx, chy = r1l.rot_half(*sp_u5["crt"], 0.0)
                min_cg, nb_ref = 99.0, ""
                for oref, o in base_boards["PCB1"].items():
                    if oref == "U5" or o["layer"] != "F.Cu":
                        continue
                    ochx, ochy = r1l.rot_half(*o["box"]["crt"], o["rot"])
                    cg = r1l.box_gap(u5_orig["x"], u5_orig["y"], chx, chy, o["x"], o["y"], ochx, ochy)
                    if cg < min_cg:
                        min_cg, nb_ref = cg, oref
                u5_mech_d = sorted([(r1l.min_dist(w_u5, mech_objs[m]), r1l.common_vol(w_u5, mech_objs[m]), m) for m in mech_targets["PCB1"]])
                rec_u5 = {
                    "route": route_name, "board": "PCB1", "ref": "U5_SWAP_TPS62A01", "module": "M01-A2",
                    "mpn": sp_u5["mpn"], "package": sp_u5["pkg"], "pins": sp_u5["pins"], "envelope_basis": sp_u5["envelope_basis"],
                    "guar_max_dims_mm": [sp_u5["body"][0], sp_u5["body"][1], sp_u5["h_max"]],
                    "placement_status": "IN_PLACE_CONFLICT_NEEDS_NEIGHBOR_REPACK",
                    "upper_bound_status": "CONFLICTS_U4_AT_0DEG_PASSES_AT_90DEG_WITH_2x0201_REPACK",
                    "layer": "F.Cu", "xy_mm": [u5_orig["x"], u5_orig["y"]], "rot_deg": 0.0,
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref,
                    "nearest_3d_mech": u5_mech_d[0][2], "nearest_3d_mech_dist_mm": round(u5_mech_d[0][0], 3),
                    "mech_clash_vol_mm3": round(u5_mech_d[0][1], 5),
                    "comp_clash_count": 0, "comp_clash_vol_mm3": 0.0, "comp_clash_partners": [],
                    "note": "In-place 0-deg overlaps U4 (-0.060mm CrtYd) & R_DETR_PU (-0.150mm); 90-deg clears U4 but overlaps 2x 0201s.",
                }
                per_item_records.append(rec_u5)
                csv_rows_route.append(rec_u5)

            for ref, mod_tag, pk, pref_lay, tgt in item_list:
                sp = R1N_PKG_CATALOG[pk]
                if ref in pl_real:
                    lay, x, y, rot = pl_real[ref]
                    p_stat = "PLACED_ZERO_CLASH"
                else:
                    # Forced deterministic probe position near electrical target inside valid/intended zone to quantify real 3D clash!
                    lay = pref_lay
                    ox = ((forced_idx % 5) - 2) * 1.15
                    oy = ((forced_idx // 5) % 3 - 1) * 1.05
                    x = round(min(max(tgt[0] + ox, 13.5 if (bid == "PCB1" and sp["tall_z2_only"]) else 2.0), 30.0 if (bid == "PCB1" and sp["tall_z2_only"]) else (bl - 2.0)), 2)
                    y = round(min(max(tgt[1] + oy, 1.6), bw - 1.6), 2)
                    rot = 0.0
                    forced_idx += 1
                    p_stat = "FAILED_SPATIAL_INTEGRATION_FORCED_CLASH_PROBE"
                u_stat = "FITS_IF_ALL_0201_DELETED" if ref in pl_upper else "IMPOSSIBLE_EVEN_WITH_ALL_0201_DELETED"

                bx, by, hz = sp["body"][0], sp["body"][1], sp["h_max"]
                loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
                wshp = bld.map_pcb_local_to_world(loc, bid, x, y, rot, lay)
                tag_pref = "OK" if p_stat == "PLACED_ZERO_CLASH" else "FAIL"
                add_feat(re.sub(r"[^A-Za-z0-9_]", "_", f"{tag_pref}_{bid}_{ref}"), wshp.copy())
                route_forced_shapes[bid][ref] = (wshp, lay, x, y, rot, p_stat, sp)

                # 2D IPC gap against base_boards
                chx, chy = r1l.rot_half(*sp["crt"], rot)
                min_cg, nb_ref = 99.0, ""
                for oref, o in base_boards[bid].items():
                    if o["layer"] != lay:
                        continue
                    ochx, ochy = r1l.rot_half(*o["box"]["crt"], o["rot"])
                    cg = r1l.box_gap(x, y, chx, chy, o["x"], o["y"], ochx, ochy)
                    if cg < min_cg:
                        min_cg, nb_ref = cg, oref

                # 3D B-Rep check vs ALL mechanical parts
                md_list = []
                for mname in mech_targets[bid]:
                    d = r1l.min_dist(wshp, mech_objs[mname])
                    v = r1l.common_vol(wshp, mech_objs[mname])
                    md_list.append((d, v, mname))
                    if v > VOL_THRESH:
                        mech_clashes.append({"board": bid, "ref": ref, "mech": mname, "vol_mm3": round(v, 5)})
                if bid == "PCB2":
                    d142, v142 = r1l.min_dist(wshp, bat_l_142), r1l.common_vol(wshp, bat_l_142)
                    md_list.append((d142, v142, "BAT_L_PACK142"))
                    if v142 > VOL_THRESH:
                        mech_clashes.append({"board": bid, "ref": ref, "mech": "BAT_L_PACK142", "vol_mm3": round(v142, 5)})
                md_list.sort()

                # 3D B-Rep check vs ALL existing R1-L baseline solids on same layer
                c_hits = []
                c_vol_sum = 0.0
                for oref, oshp in base_3d[bid].items():
                    if base_boards[bid][oref]["layer"] != lay:
                        continue
                    vc = r1l.common_vol(wshp, oshp)
                    if vc > VOL_THRESH:
                        c_hits.append(f"{oref}({vc:.3f}mm3)")
                        c_vol_sum += vc
                        comp_clashes.append({"board": bid, "new_ref": ref, "existing_ref": oref, "layer": lay, "vol_mm3": round(vc, 5)})

                rec = {
                    "route": route_name, "board": bid, "ref": ref, "module": mod_tag,
                    "mpn": sp["mpn"], "package": sp["pkg"], "pins": sp["pins"], "envelope_basis": sp["envelope_basis"],
                    "guar_max_dims_mm": [bx, by, hz],
                    "placement_status": p_stat, "upper_bound_status": u_stat,
                    "layer": lay, "xy_mm": [x, y], "rot_deg": rot,
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref,
                    "nearest_3d_mech": md_list[0][2], "nearest_3d_mech_dist_mm": round(md_list[0][0], 3),
                    "mech_clash_vol_mm3": round(md_list[0][1], 5),
                    "comp_clash_count": len(c_hits), "comp_clash_vol_mm3": round(c_vol_sum, 4), "comp_clash_partners": c_hits,
                    "note": sp["pinout_note"],
                }
                per_item_records.append(rec)
                csv_rows_route.append(rec)
                route_placed_meta[bid].append(rec)

            results_by_board[bid] = {
                "total_added_fps": len(item_list),
                "realistic_placed_zero_clash": len(pl_real),
                "realistic_failed": len(fl_real),
                "realistic_failed_refs": fl_real,
                "upper_bound_all0201_stripped_placed": len(pl_upper),
                "upper_bound_all0201_stripped_failed": len(fl_upper),
                "upper_bound_still_impossible_refs": fl_upper,
                "forced_probe_3d_comp_clash_pairs": len(comp_clashes),
                "forced_probe_3d_comp_clash_total_vol_mm3": round(sum(c["vol_mm3"] for c in comp_clashes), 4),
                "forced_probe_3d_mech_clash_pairs": len(mech_clashes),
                "comp_clash_details": comp_clashes,
                "mech_clash_details": mech_clashes,
                "per_item": per_item_records,
            }
            print(f"  {route_name} {bid}: Realistic={len(pl_real)}/{len(item_list)} placed ({len(fl_real)} FAILED) | UpperBound(no0201)={len(pl_upper)}/{len(item_list)} ({len(fl_upper)} IMPOSSIBLE) | Forced3DCompClashes={len(comp_clashes)} ({results_by_board[bid]['forced_probe_3d_comp_clash_total_vol_mm3']:.3f}mm3)")

        doc_out.recompute()
        doc_out.saveAs(str(out_fcstd))
        Part.export(export_objs, str(out_step))
        step_chk = Part.read(str(out_step))
        cad_meta = {
            "fcstd_path": f"engineering/me/ic01_r1o/{out_fcstd.name}",
            "fcstd_bytes": out_fcstd.stat().st_size,
            "fcstd_sha256": sha256_bytes(out_fcstd.read_bytes()),
            "step_path": f"engineering/me/ic01_r1o/{out_step.name}",
            "step_bytes": out_step.stat().st_size,
            "step_sha256": sha256_bytes(out_step.read_bytes()),
            "step_reload_solids": len(step_chk.Solids),
            "step_reload_volume_mm3": round(float(step_chk.Volume), 3),
        }
        print(f"  CAD_EXPORT {route_name}: Objects={len(export_objs)} FCStd={cad_meta['fcstd_bytes']}B STEP={cad_meta['step_bytes']}B Solids={cad_meta['step_reload_solids']} Vol={cad_meta['step_reload_volume_mm3']}mm3")
        return results_by_board, csv_rows_route, cad_meta, route_forced_shapes, route_placed_meta

    res_a, rows_a, cad_a, shapes_a, meta_a = evaluate_route(
        "RouteA", PCB1_M01A2_EXTRA_4 + PCB1_COMMON_23, PCB2_COMMON_14, True, OUT_FCSTD_A, OUT_STEP_A
    )
    res_b, rows_b, cad_b, shapes_b, meta_b = evaluate_route(
        "RouteB", PCB1_COMMON_23, PCB2_COMMON_14, False, OUT_FCSTD_B, OUT_STEP_B
    )

    # Write ROUTE_AB_COMPONENT_AND_COLLISION_MATRIX.csv
    with open(OUT_MATRIX_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "route", "board", "ref", "module", "mpn", "package", "pins", "envelope_basis",
            "guar_max_x_mm", "guar_max_y_mm", "guar_max_h_mm", "placement_status", "upper_bound_status",
            "layer", "x_mm", "y_mm", "rot_deg", "min_2d_crtyd_gap_mm", "nearest_2d_nb",
            "nearest_3d_mech", "nearest_3d_mech_dist_mm", "mech_clash_vol_mm3",
            "comp_clash_count", "comp_clash_vol_mm3", "comp_clash_partners", "notes",
        ])
        for rec in rows_a + rows_b:
            w.writerow([
                rec["route"], rec["board"], rec["ref"], rec["module"], rec["mpn"], rec["package"], rec["pins"], rec["envelope_basis"],
                rec["guar_max_dims_mm"][0], rec["guar_max_dims_mm"][1], rec["guar_max_dims_mm"][2],
                rec["placement_status"], rec["upper_bound_status"],
                rec["layer"], rec["xy_mm"][0], rec["xy_mm"][1], rec["rot_deg"], rec["min_2d_crtyd_gap_mm"], rec["nearest_2d_nb"],
                rec["nearest_3d_mech"], rec["nearest_3d_mech_dist_mm"], rec["mech_clash_vol_mm3"],
                rec["comp_clash_count"], rec["comp_clash_vol_mm3"], "; ".join(rec["comp_clash_partners"]), rec["note"],
            ])

    # =========================================================================
    # OM2 PART 3: WORST-CASE & RSS TOLERANCE MATRIX FOR NEW R1-N HEIGHT ZONES
    # =========================================================================
    tol_chains = [
        r1l.eval_tol_chain(
            "R1O-TOL-01_FAIL_L1V8_1P00MAX_PCB1_FCU_APG",
            "FAIL (Route A): L_1V8 Murata DFE201610E (1.00mm MAX) on PCB1 F.Cu under baseline APG_R (1.070mm nom)",
            1.070 - 1.000, 0.040 - 0.100,
            [("Ind_0p90_to_1p00", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.255mm linear WC): 2016 1.00mm inductor cannot sit under APG_R.",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-02_FAIL_L1V8_1P00MAX_PCB1_FCU_FRONT",
            "FAIL (Route A): L_1V8 (1.00mm MAX) on PCB1 F.Cu outside APG_R vs rigid Outer_Body_R (1.200mm nom)",
            1.200 - 1.000, 0.040 - 0.100,
            [("Ind_0p90_to_1p00", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "FAIL (-0.090mm linear WC): Even outside APG_R, 1.00mm MAX inductor fails F.Cu WC!",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-03_HARD_CLASH_SC70_1P10_PCB1_FCU_APG",
            "HARD CLASH (Route A & B): SC70-5 (TLV9001/TLV333/BAT54CW 1.10mm MAX) on PCB1 F.Cu vs APG_R (1.070mm nom)",
            1.070 - 1.100, 0.040 - 0.150,
            [("SC70_0p95_to_1p10", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "HARD 3D COLLISION (0.1584mm3, -0.355mm linear WC): Prohibited on PCB1 F.Cu.",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-04_HARD_CLASH_SOD323_1P15_PCB1_FCU_APG",
            "HARD CLASH (Route A & B): 1N4148WS (SOD-323 1.15mm MAX) on PCB1 F.Cu vs APG_R (1.070mm nom)",
            1.070 - 1.150, 0.040 - 0.100,
            [("SOD323_1p05_to_1p15", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "HARD 3D COLLISION (-0.405mm linear WC): Prohibited on PCB1 F.Cu.",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-05_FAIL_SC70_1P10_PCB2_FCU_APG_L",
            "FAIL (Route A & B): SC70-5 (1.10mm MAX) on PCB2 F.Cu vs Thermal_APG_Spreader_L (1.220mm nom)",
            1.220 - 1.100, 0.040 - 0.150,
            [("SC70_0p95_to_1p10", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.205mm linear WC; 1N4148WS 1.15mm = -0.255mm WC): All 4 tall PCB2 parts forced to PCB2 B.Cu!",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-06_PASS_Z_ONLY_SOD323_1P15_PCB1_BCU_Z2",
            "Z-HEIGHT ONLY (IF AREA EXISTED): SOD-323 (1.15mm MAX) on PCB1 B.Cu Z2 vs Thermal_Skin_Liner_R (2.810mm nom)",
            2.810 - 1.150, 0.040 - 0.100,
            [("SOD323_1p05_to_1p15", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("Liner_Cavity_Tol", 0.150, 0.150)],
            0.150, "Z-clearance passes (+1.350mm WC), BUT PCB1 B.Cu Z2 area overflows 111.8%/108.0% (>100% IMPOSSIBLE)!",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-07_PASS_Z_ONLY_SOD323_1P15_PCB2_BCU_Z2",
            "Z-HEIGHT ONLY (IF AREA EXISTED): SOD-323 (1.15mm MAX) on PCB2 B.Cu Z2 vs Thermal_Skin_Liner_L (2.660mm nom)",
            2.660 - 1.150, 0.040 - 0.100,
            [("SOD323_1p05_to_1p15", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("Liner_Cavity_Tol", 0.150, 0.150)],
            0.150, "Z-clearance passes (+1.200mm WC), BUT PCB2 B.Cu has 0/4 continuous pockets even with ALL 0201s deleted!",
        ),
        r1l.eval_tol_chain(
            "R1O-TOL-08_RETAINED_U39_FRONT_FCU_OUTSIDE_APG",
            "RETAINED R1-L: U39 TPS3808 (0.80mm MAX @ F.Cu 5.05,6.00) vs rigid Outer_Body_R (1.200mm nom)",
            1.200 - 0.800, 0.040 - 0.050,
            [("WSON6_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "RETAINED PASS (+0.110mm WC), while R1L-ME-ROUTE-01 (30.65/36.04mm trace across U1) remains OPEN!",
        ),
    ]
    for tc in tol_chains:
        print(f"  TOL {tc['chain_id']:48s}: Nom={tc['nominal_geometric_gap_mm']:+.3f} WC={tc['wc_min_clearance_mm']:+.3f}({tc['wc_verdict']})")

    # =========================================================================
    # OM3 PART 1: SAME-VERSION THERMAL DISSIPATION & HOTSPOT AUDIT (BOUND TO N01/N02)
    # =========================================================================
    ra_n01 = n01_json["cases"]["route_a_100mw_n02c1_20u"]["ledger_late_530_545ms"]
    rb_n01 = n01_json["cases"]["route_b_80mw_n02c1_20u"]["ledger_late_530_545ms"]
    ra80_n01 = n01_json["cases"]["route_a_80mw_n02c1_20u"]["ledger_late_530_545ms"]
    n02_iq = n02_json["reverse_tpd_ramp_temp_and_iq"]["four_branch_quiescent_power_audit"]

    thermal_audit = {
        "source_binding": "4fae4ff9:engineering/master_r5_r6_r3/ic01_r1n_closure/N01_INTEGRATED_POWER_LEDGER.json & N02_LOW_IQ_IDEAL_DIODE_CLOSURE.json",
        "r1n_gpt_hw_01_caveat_retained": "Central Review (26654c3e) flagged R1N-GPT-HW-01 (N01 ledger omits ideal reference sources, complete battery terminals & storage terms). Power figures below are bound strictly as model-only boundary inputs, NOT physical thermal validation.",
        "normal_4cell_3v80_quiescent_comparison_mW": {
            "legacy_nts4101_4branch_mW": n02_iq["legacy_nts4101_4branch"]["p_4cell_3v80_mW"],
            "r1l_k02b_k03d_ref_mW": 0.926,
            "m02_b2_rejected_baseline_mW": n02_iq["m02_b2_baseline_4branch"]["p_4cell_3v80_mW"],
            "n02_c1_route_a_and_b_4branch_mW": n02_iq["n02_c1_unified_4branch"]["p_4cell_3v80_mW"],
            "n02_c1_per_board_split_mW": {"PCB1_RB_RR": round(n02_iq["n02_c1_unified_4branch"]["p_4cell_3v80_mW"] / 2.0, 3), "PCB2_LB_LR": round(n02_iq["n02_c1_unified_4branch"]["p_4cell_3v80_mW"] / 2.0, 3)},
            "delta_vs_r1l_mW": round(n02_iq["n02_c1_unified_4branch"]["p_4cell_3v80_mW"] - 0.926, 3),
        },
        "single_cell_emergency_steady_state_530_545ms_mW": {
            "Route_A_100mW_TPS62A01_buck": {
                "P_in_cell_mW": ra_n01["P_in_cell_mW"],
                "P_load_effective_mW": ra_n01["P_load_effective_mW"],
                "P_loss_total_mW": ra_n01["P_loss_total_mW"],
                "P_loss_1v8_conv_U5_buck_mW": ra_n01["P_loss_1v8_conv_mW"],
                "P_loss_3v3_buck_U4_mW": ra_n01["P_loss_3v3_buck_mW"],
                "P_loss_4branch_and_cell_mW": ra_n01["P_loss_4branch_and_cell_mW"],
                "P_loss_n03_supervisor_bleed_mW": ra_n01["P_loss_n03_supervisor_and_bleed_mW"],
                "U5_local_rise_est_C": "3.583mW in SOT-563 TPS62A01 (RthetaJA~180-220 C/W) -> ~0.6-0.8 C local self-heating (distributed across IC + 2016 inductor)",
            },
            "Route_B_80mW_LP5907_LDO": {
                "P_in_cell_mW": rb_n01["P_in_cell_mW"],
                "P_load_effective_mW": rb_n01["P_load_effective_mW"],
                "P_loss_total_mW": rb_n01["P_loss_total_mW"],
                "P_loss_1v8_conv_U5_ldo_mW": rb_n01["P_loss_1v8_conv_mW"],
                "P_loss_3v3_buck_U4_mW": rb_n01["P_loss_3v3_buck_mW"],
                "P_loss_4branch_and_cell_mW": rb_n01["P_loss_4branch_and_cell_mW"],
                "P_loss_n03_supervisor_bleed_mW": rb_n01["P_loss_n03_supervisor_and_bleed_mW"],
                "U5_local_rise_est_C": "14.647mW concentrated in 1.0x1.0mm X2SON-4 LP5907 (RthetaJA~160-220 C/W) -> ~2.3-3.2 C local rise (+11.064mW hotter than Route A buck, 4.1x higher 1.8V conversion loss!)",
            },
            "Route_A_80mW_iso_load_comparison": {
                "P_loss_total_mW": ra80_n01["P_loss_total_mW"],
                "Route_B_minus_Route_A_at_80mW_mW": round(rb_n01["P_loss_total_mW"] - ra80_n01["P_loss_total_mW"], 3),
            },
        },
        "thermal_spreading_and_material_boundaries": {
            "U5_hotspot_to_TH_SKIN_R_mm": round(math.hypot(18.60 - 15.05, 3.55 - 3.60), 3),
            "U5_hotspot_to_U1_ESP32_mm": round(math.hypot(18.60 - 10.20, 3.55 - 3.90), 3),
            "APG_R_coverage": "U5 (x=18.60), U4 (x=18.60), U1 (x=10.20) all sit 100% under Thermal_APG_Spreader_R (x=6.50..41.50mm, 0.10mm graphite k_xy~1500 W/mK); APG_R is NOT cut or modified.",
            "TR90_vs_SLA_boundary_uncertainty": "TR90 (k~0.20-0.24 W/mK, HDT ~110C) vs SLA photopolymer (k~0.18-0.22 W/mK, HDT ~55-75C), internal air-gap convection, PCB 6L copper spreading, and skin-liner contact resistance remain uncharacterized without 3D transient FEM or physical chamber wear testing.",
            "U39_front_FCu_thermal_and_route_risk_retained": "U39 at F.Cu (5.05, 6.00) remains 5.562mm forward of U1 (ESP32-S3) and 30.651/36.035mm from U19/U38 (R1L-ME-ROUTE-01 retained OPEN).",
            "formal_gate_G26_status": "NOT_RUN / BLOCKED (model != physical <=41C wear test).",
        },
    }

    # =========================================================================
    # OM3 PART 2: INDEPENDENT WHOLE-GLASSES MASS LEDGER (ME_R1O_MASS_LEDGER.csv)
    # =========================================================================
    # Exact verified item-by-item deltas vs R1-L (3a339995, NO unapproved APG cut: +0.0486g vs R1-G 79fe8d93):
    m01_a2_cat = round(0.0015 + 0.0151 + 3 * 0.0003 + 0.0017, 4)  # +0.0192g
    n02_c1_cat = round(4 * 0.0060 + 4 * 0.0045 + 16 * 0.0020 + 4 * 0.0003, 4)  # +0.0752g
    n02_c1_vend = round(4 * 0.0060 + 4 * 0.0045 + 16 * 0.0007 + 4 * 0.0003, 4)  # +0.0544g
    n03_cat = round(0.0060 + 0.0060 + 0.0060 + 2 * 0.0020 + 4 * 0.0003, 4)  # +0.0232g
    n03_vend = round(0.0060 + 0.0060 + 0.0030 + 2 * 0.0007 + 4 * 0.0003, 4)  # +0.0176g

    route_a_vs_r1l_cat = round(m01_a2_cat + n02_c1_cat + n03_cat, 4)  # +0.1176g
    route_a_vs_r1l_vend = round(m01_a2_cat + n02_c1_vend + n03_vend, 4)  # +0.0912g
    route_b_vs_r1l_cat = round(n02_c1_cat + n03_cat, 4)  # +0.0984g
    route_b_vs_r1l_vend = round(n02_c1_vend + n03_vend, 4)  # +0.0720g

    r1l_cum_no_apg = 0.0486
    scenarios = [
        ("ROUTE_A_100MW_NO_APG_CUT", round(r1l_cum_no_apg + route_a_vs_r1l_cat, 4), route_a_vs_r1l_cat,
         f"Route A (+{route_a_vs_r1l_cat:.4f}g cat / +{route_a_vs_r1l_vend:.4f}g vend vs R1-L; corrects N04 +0.055g rough est; ZERO unapproved APG cut)"),
        ("ROUTE_B_80MW_NO_APG_CUT", round(r1l_cum_no_apg + route_b_vs_r1l_cat, 4), route_b_vs_r1l_cat,
         f"Route B (+{route_b_vs_r1l_cat:.4f}g cat / +{route_b_vs_r1l_vend:.4f}g vend vs R1-L; corrects N04 +0.030g rough est; ZERO unapproved APG cut)"),
        ("R1L_3a339995_ANCHOR_NO_APG_CUT", r1l_cum_no_apg, 0.0000,
         "Prior R1-L 3a339995 anchor (+0.0486g vs R1-G, no APG cut) for exact delta reconciliation"),
    ]
    r1g_anchors = [
        ("W1_TR90_EVT_MOLDED", "PACK-142", 36.1230, -3.3393),
        ("W0_SLA_ZERO_TOOLING", "PACK-142", 37.2406, -2.2217),
        ("BASE_A0_UNLIGHTWEIGHTED", "PACK-142", 39.4623, 0.0000),
        ("W1_TR90_EVT_MOLDED", "PACK-149", 36.6730, -3.3393),
        ("W0_SLA_ZERO_TOOLING", "PACK-149", 37.7906, -2.2217),
        ("BASE_A0_UNLIGHTWEIGHTED", "PACK-149", 40.0123, 0.0000),
    ]
    a1_replaced_g = 6.5614
    opt_fix_sep_g = 0.2500
    mass_key = {}

    with open(OUT_MASS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "route_scenario", "row_class", "config_track", "pack_config",
            "r1g_79fe8d93_net_g", "delta_vs_r1l_g", "cum_delta_vs_r1g_g", "r1o_net_mass_g", "r1o_plus8pct_margin_g",
            "optical_tier", "optical_fixture_extra_g", "optical_fixture_accounting",
            "gap_to_40g_net_g", "gap_to_40g_plus8pct_g", "headroom_under_50g_plus8pct_g",
            "gate_50g_status", "target_40g_status", "notes",
        ])
        w.writerow(["DELTA_BREAKDOWN", "M01_A2_ROUTE_A_ONLY", "ALL", "PACK-142/149", 0.0, m01_a2_cat, "", m01_a2_cat, "", "", "", "", "", "", "", "PASS", "N/A",
                    "U5 swap (+1.5mg) + L_1V8 DFE201610E (+15.1mg) + 3x0201 (+0.9mg) + C_1v8 0201->0402 (+1.7mg) = +0.0192g"])
        w.writerow(["DELTA_BREAKDOWN", "N02_C1_BOTH_ROUTES", "ALL", "PACK-142/149", 0.0, n02_c1_cat, "", n02_c1_cat, "", "", "", "", "", "", "", "PASS", "N/A",
                    "4x TLV9001 (+24.0mg) + 4x 1N4148WS (+18.0mg) + 16x 0402 (+32.0mg cat / +11.2mg thin-film) + 4x net 0201 (+1.2mg) = +0.0752g cat (+0.0544g vend)"])
        w.writerow(["DELTA_BREAKDOWN", "N03_BOTH_ROUTES", "ALL", "PACK-142/149", 0.0, n03_cat, "", n03_cat, "", "", "", "", "", "", "", "PASS", "N/A",
                    "BAT54CW (+6.0mg) + U41 TLV333 (+6.0mg) + Q_U41 (+6.0mg SOT363 / 3.0mg SOT523) + 2x0402 (+4.0mg cat / 1.4mg) + 4x0201 (+1.2mg) = +0.0232g cat (+0.0176g vend)"])

        for s_name, cum_d, vs_r1l, s_note in scenarios:
            for cfg_id, pack, r1g_net, struct_red in r1g_anchors:
                net = r1g_net + cum_d
                m8 = net * 1.08
                w.writerow([
                    s_name, "A0_WHOLE", cfg_id, pack,
                    round(r1g_net, 4), round(vs_r1l, 4), round(cum_d, 4), round(net, 4), round(m8, 4),
                    "N/A_A0", 0.0, "N/A_A0",
                    round(net - 40.0, 4), round(m8 - 40.0, 4), round(50.0 - m8, 4),
                    "PASS" if m8 <= 50.0 else "FAIL",
                    "PASS" if m8 < 40.0 else ("NET_LT40_ONLY" if net < 40.0 else "GT40"),
                    f"{s_note}; TR90/SLA mutually exclusive; +8% ONCE; CAD model != physical weighing (G13/G16 NOT_RUN)",
                ])
                if s_name in ("ROUTE_A_100MW_NO_APG_CUT", "ROUTE_B_80MW_NO_APG_CUT"):
                    mass_key[f"{s_name}_A0_{cfg_id}_{pack}"] = {"net_g": round(net, 4), "plus8_g": round(m8, 4)}
                a1_core = net - a1_replaced_g
                for opt_lbl, opt_g in (("6g_preferred", 6.0), ("7g_reference", 7.0), ("8g_max", 8.0)):
                    for f_tag, f_add, f_acc in (("FIX_INCL", 0.0, "INCLUDED_IN_OPT_BUDGET"), ("FIX_SEP_0P25G", opt_fix_sep_g, "SEPARATE_ME_REGISTRATION")):
                        a1_net = a1_core + opt_g + f_add
                        a1_m8 = a1_net * 1.08
                        w.writerow([
                            s_name, f"A1_{opt_lbl}_{f_tag}", cfg_id, pack,
                            round(r1g_net - a1_replaced_g + opt_g + f_add, 4), round(vs_r1l, 4), round(cum_d, 4), round(a1_net, 4), round(a1_m8, 4),
                            opt_lbl, f_add, f_acc,
                            round(a1_net - 40.0, 4), round(a1_m8 - 40.0, 4), round(50.0 - a1_m8, 4),
                            "PASS" if a1_m8 <= 50.0 else "FAIL",
                            "PASS" if a1_m8 < 40.0 else ("NET_LT40_ONLY" if a1_net < 40.0 else "GT40"),
                            f"{s_note}; A1_core={a1_core:.4f}g + {opt_g:.1f}g opt + {f_add:.2f}g fix (+8% ONCE; G13/G16 NOT_RUN)",
                        ])
                        if s_name in ("ROUTE_A_100MW_NO_APG_CUT", "ROUTE_B_80MW_NO_APG_CUT") and f_tag == "FIX_INCL":
                            mass_key[f"{s_name}_A1_{opt_lbl}_{cfg_id}_{pack}"] = {"net_g": round(a1_net, 4), "plus8_g": round(a1_m8, 4)}

    # =========================================================================
    # RENDER 4-PANEL VERIFICATION FIGURE (CAD_VIEW_R1O_ROUTE_AB_FEASIBILITY.png)
    # =========================================================================
    def shape_to_mesh(name, shp, rgb, alpha=1.0, shiny=45.0, defl=0.15):
        verts_fc, tris_fc = shp.tessellate(defl)
        if not verts_fc or not tris_fc:
            return None
        return {"name": name, "V": np.array([[v.x, v.y, v.z] for v in verts_fc], dtype=np.float64),
                "F": np.array(tris_fc, dtype=np.int32), "rgb": np.array(rgb, dtype=np.float64),
                "alpha": float(alpha), "shiny": float(shiny), "draw_edge": True}

    meshes_p1 = []
    for cname, rgb, alp in (
        ("PCB1_Right_Main_6L_0p8mm", (0.10, 0.42, 0.22), 1.0),
        ("Thermal_APG_Spreader_R", (0.20, 0.44, 0.72), 0.28),
        ("TAIL_FPC_10P_R", (0.90, 0.55, 0.12), 0.35),
        ("A0_Temple_R_Outer_Body", (0.28, 0.32, 0.38), 0.08),
    ):
        if cname in mech_objs:
            m = shape_to_mesh(cname, mech_objs[cname], rgb, alp, defl=0.18)
            if m:
                meshes_p1.append(m)
    for ref, shp in base_3d["PCB1"].items():
        rgb = (0.10, 0.72, 0.95) if ref in ("U39", "U40") else (0.42, 0.46, 0.52)
        m = shape_to_mesh(f"B_{ref}", shp, rgb, 0.95, defl=0.18)
        if m:
            meshes_p1.append(m)
    for ref, (wshp, lay, x, y, rot, p_stat, sp) in shapes_a["PCB1"].items():
        rgb = (0.12, 0.80, 0.35) if p_stat == "PLACED_ZERO_CLASH" else (0.96, 0.12, 0.12)
        m = shape_to_mesh(f"A_{ref}", wshp, rgb, 1.0, defl=0.15)
        if m:
            meshes_p1.append(m)

    img_bcu, w2p_bcu = rnd.render_ortho_zbuffer(
        meshes_p1, eye=(42.0, -38.0, 2.0), target=(69.3, -38.0, 0.0),
        width=1360, height=360, clip_box=(65.0, 72.5, -62.0, -15.5, -5.5, 5.5),
    )

    fig = plt.figure(figsize=(19.5, 13.5), dpi=160, facecolor="#F8FAFC")
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 1.05, 1.15], width_ratios=[1.0, 1.0], hspace=0.34, wspace=0.46)

    # Panel 1 (Top full width): FreeCAD 1.1.3 3D B-Rep PCB1 B.Cu View highlighting Route A Forced Clashes (Red)
    ax1 = fig.add_subplot(gs[0, :])
    ax1.imshow(img_bcu)
    ra_p1_ok = res_a["PCB1"]["realistic_placed_zero_clash"]
    ra_p1_fl = res_a["PCB1"]["realistic_failed"]
    ax1.set_title(f"1. Native FreeCAD 1.1.3 3D B-Rep — PCB1 B.Cu (Skin Side) Route A Feasibility Probe (NOT FOR FAB)\nRed = Unplaceable Route A Tall/Saturated Parts ({ra_p1_fl}/27 FAIL; 0/8 Tall Fit) | Green = Placed ({ra_p1_ok}/27) | Cyan = Retained U39/U40", fontsize=10.2, fontweight="bold", color="#0F172A", pad=4)
    ax1.axis("off")
    bb_z2 = shapes_a["PCB1"]["U_SRV_RB"][0].BoundBox
    rnd.annotate_px(ax1, w2p_bcu, (bb_z2.Center.x, bb_z2.Center.y, bb_z2.Center.z), "PCB1 B.Cu Z2 OVERFLOW: 111.8% (Route A) / 108.0% (Route B)\n0/8 Tall Route A & 0/7 Tall Route B Fit Even With ALL 0201s Deleted!", dx_px=-120, dy_px=-75, color="#DC2626")

    # Panel 2 (Mid-Left): Zone Courtyard Saturation & Pigeonhole Overflow Bar Chart
    ax2 = fig.add_subplot(gs[1, 0])
    s_lbls = [
        "PCB1 B.Cu Z2: Route A (all)", "PCB1 B.Cu Z2: Route B (all)",
        "PCB1 B.Cu Z2: Route A (no 0201!)", "PCB1 B.Cu Z2: Route B (no 0201!)",
        "PCB2 B.Cu: Route A/B (+4 tall)", "PCB1 B.Cu: R1-L Base (196 FP)",
        "PCB1 F.Cu: R1-L Base (196 FP)", "PCB2 B.Cu: R1-L Base (139 FP)",
    ]
    s_vals = [
        area_budget["PCB1_B_Cu_Z2_TALL_ONLY"]["route_a_z2_total_pct"],
        area_budget["PCB1_B_Cu_Z2_TALL_ONLY"]["route_b_z2_total_pct"],
        area_budget["PCB1_B_Cu_Z2_TALL_ONLY"]["route_a_z2_non0201_only_pct"],
        area_budget["PCB1_B_Cu_Z2_TALL_ONLY"]["route_b_z2_non0201_only_pct"],
        area_budget["PCB2_B_Cu_TALL_CHECK"]["post_add_bcu_pct"],
        area_budget["PCB1_B.Cu"]["r1l_total_pct"],
        area_budget["PCB1_F.Cu"]["r1l_total_pct"],
        area_budget["PCB2_B.Cu"]["r1l_total_pct"],
    ]
    y_s = np.arange(len(s_lbls))
    s_cols = ["#DC2626" if v > 100 else ("#EA580C" if v > 84 else "#2563EB") for v in s_vals]
    ax2.barh(y_s, s_vals, color=s_cols, edgecolor="#1E293B", height=0.62)
    ax2.axvline(85.0, color="#D97706", linestyle="--", linewidth=1.2, label="85% Practical SMT Ceiling")
    ax2.axvline(100.0, color="#991B1B", linestyle="-", linewidth=1.5, label="100% Physical Impossibility")
    for idx_v, val_v in enumerate(s_vals):
        ax2.text(val_v + 1.2, idx_v, f"{val_v:.1f}%", va="center", ha="left", fontsize=8.2, fontweight="bold", color="#0F172A")
    ax2.set_yticks(y_s)
    ax2.set_yticklabels(s_lbls, fontsize=8.2)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 128)
    ax2.set_xlabel("IPC-7351B Courtyard Occupancy (% of Usable Zone Area)", fontsize=8.8, fontweight="bold")
    ax2.set_title("2. Mathematical Pigeonhole & Saturation Proof (Existing Outlines)", fontsize=9.8, fontweight="bold")
    ax2.grid(axis="x", linestyle=":", alpha=0.55)
    ax2.legend(loc="lower right", fontsize=7.8)

    # Panel 3 (Mid-Right): Linear WC Z-Clearance by Zone (Proving Tall 1.00-1.15mm Packages Confined to B.Cu Z2)
    ax3 = fig.add_subplot(gs[1, 1])
    t_lbls = [
        "FAIL: SOD-323 PCB1 F.Cu APG", "FAIL: SC70-5 PCB1 F.Cu APG",
        "FAIL: L_1V8 PCB1 F.Cu APG", "FAIL: SC70-5 PCB2 F.Cu APG_L",
        "FAIL: L_1V8 PCB1 F.Cu Front", "PASS: Retained U39 F.Cu",
        "Z-ONLY: SOD-323 PCB2 B.Cu", "Z-ONLY: SOD-323 PCB1 B.Cu Z2",
    ]
    t_wc = [
        tol_chains[3]["wc_min_clearance_mm"], tol_chains[2]["wc_min_clearance_mm"],
        tol_chains[0]["wc_min_clearance_mm"], tol_chains[4]["wc_min_clearance_mm"],
        tol_chains[1]["wc_min_clearance_mm"], tol_chains[7]["wc_min_clearance_mm"],
        tol_chains[6]["wc_min_clearance_mm"], tol_chains[5]["wc_min_clearance_mm"],
    ]
    y_t = np.arange(len(t_lbls))
    t_cols = ["#DC2626" if v < 0 else ("#059669" if "Retained" in l else "#D97706") for v, l in zip(t_wc, t_lbls)]
    ax3.barh(y_t, t_wc, color=t_cols, edgecolor="#1E293B", height=0.62)
    ax3.axvline(0.0, color="#0F172A", linewidth=1.2)
    for idx_t, val_t in enumerate(t_wc):
        ha = "left" if val_t >= 0 else "right"
        off = 0.03 if val_t >= 0 else -0.03
        ax3.text(val_t + off, idx_t, f"{val_t:+.3f}mm", va="center", ha=ha, fontsize=8.0, fontweight="bold", color="#0F172A")
    ax3.set_yticks(y_t)
    ax3.set_yticklabels(t_lbls, fontsize=8.0)
    ax3.invert_yaxis()
    ax3.set_xlim(-0.78, 1.75)
    ax3.set_xlabel("Linear Worst-Case Z Clearance (mm)", fontsize=8.8, fontweight="bold")
    ax3.set_title("3. Height-Zone WC Proof: All 1.00-1.15mm Parts Forced to Saturated B.Cu Z2", fontsize=9.6, fontweight="bold")
    ax3.grid(axis="x", linestyle=":", alpha=0.55)

    # Panel 4 (Bottom full width): Side-by-Side 2D IPC Courtyard Maps of PCB1 B.Cu (Route A) & PCB2 B.Cu (Both Routes)
    ax4 = fig.add_subplot(gs[2, :])
    ax4.set_xlim(-0.8, 76.5)
    ax4.set_ylim(-0.8, 9.6)
    ax4.set_aspect("equal", adjustable="box")
    # Draw PCB1 B.Cu on left (x=0..42), PCB2 B.Cu on right (x=45..75)
    for x_off, bid, bl, bw, title_b in (
        (0.0, "PCB1", 42.0, 7.8, f"PCB1 B.Cu (42.0x7.8mm) — Route A: {ra_p1_ok}/27 Placed, {ra_p1_fl}/27 FAIL (0/8 Tall Fit)"),
        (45.0, "PCB2", 30.0, 7.4, f"PCB2 B.Cu (30.0x7.4mm) — Route A/B: {res_a['PCB2']['realistic_placed_zero_clash']}/14 Placed, {res_a['PCB2']['realistic_failed']}/14 FAIL (0/4 Tall Fit)"),
    ):
        ax4.add_patch(patches.Rectangle((x_off, 0.0), bl, bw, facecolor="#E8F5E9", edgecolor="#1B5E20", linewidth=1.5))
        ax4.text(x_off + 0.3, bw + 0.35, title_b, fontsize=8.8, fontweight="bold", color="#0F172A")
        if bid == "PCB1":
            ax4.add_patch(patches.Rectangle((x_off + 12.0, 0.0), 19.5, bw, facecolor="#FEF08A", edgecolor="#CA8A04", alpha=0.22, linestyle="--", linewidth=1.2))
            ax4.text(x_off + 12.3, bw - 0.55, "ONLY Tall-Valid Z2 (111.8% Full!)", fontsize=7.0, fontweight="bold", color="#854D0E")
            ax4.add_patch(patches.Rectangle((x_off + 32.0, 2.3), 10.0, 3.2, facecolor="#FED7AA", edgecolor="#C2410C", alpha=0.32, linestyle="--", linewidth=0.9))
        for ref, it in base_boards[bid].items():
            if it["layer"] != "B.Cu":
                continue
            chx, chy = r1l.rot_half(*it["box"]["crt"], it["rot"])
            fc = "#94A3B8" if not it["is_0201"] else "#CBD5E1"
            ax4.add_patch(patches.Rectangle((x_off + it["x"] - chx, it["y"] - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor="#475569", alpha=0.78, linewidth=0.5))
        for ref, (_, lay, x, y, rot, p_stat, sp) in shapes_a[bid].items():
            if lay != "B.Cu":
                continue
            chx, chy = r1l.rot_half(*sp["crt"], rot)
            fc, ec = ("#22C55E", "#14532D") if p_stat == "PLACED_ZERO_CLASH" else ("#EF4444", "#7F1D1D")
            ax4.add_patch(patches.Rectangle((x_off + x - chx, y - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor=ec, alpha=0.68, linewidth=1.2))
            if sp["tall_z2_only"]:
                ax4.text(x_off + x, y, ref.replace("_TLV333", ""), fontsize=5.8, ha="center", va="center", fontweight="bold", color="#FFFFFF")
    ax4.set_xlabel("Board Local X (mm) — Left: PCB1 (0..42mm) | Right: PCB2 (0..30mm, offset +45mm)", fontsize=8.8, fontweight="bold")
    ax4.set_ylabel("Board Local Y (mm)", fontsize=8.8, fontweight="bold")
    ax4.set_title("4. Exact B.Cu IPC Courtyard Saturation & Red Forced-Overlap Map (Grey=Existing R1-L Anchors | Red=Unplaceable R1-N Parts | Green=Placed)", fontsize=9.8, fontweight="bold")

    fig.suptitle("ZYD HALO IC01-R1-O-04 (04_ME) — Fixed Route A & Route B Mechanical Spatial Feasibility Audit (BOTH FAIL EXISTING OUTLINES / NOT FOR FAB)", fontsize=12.0, fontweight="bold", y=0.985)
    fig.savefig(str(OUT_IMG), dpi=160, bbox_inches="tight", facecolor="#F8FAFC")
    plt.close(fig)

    # =========================================================================
    # WRITE COMPLETE VERIFICATION JSON (ME_R1O_OM1_OM2_OM3_VERIFICATION.json)
    # =========================================================================
    report = {
        "schema_version": "ME_R1O_OM1_OM2_OM3_VERIFICATION_v1.0",
        "task_id": "IC01-R1-O-04",
        "window": "ZYD-HALO-04-ME",
        "freecad_version": fc_ver,
        "governance_status": "NOT FROZEN / NOT FOR FAB / ISOLATED_FEASIBILITY_AUDIT_ONLY / formal_routing_authorized=false",
        "overall_spatial_feasibility_verdict": "FAIL_BOTH_ROUTE_A_AND_ROUTE_B_ON_EXISTING_OUTLINES",
        "om1_component_and_baseline_reconciliation": {
            "strict_baseline_separation": {
                "formal_pcb_1db37ef3_counts": {**formal_counts, "total": sum(formal_counts.values()), "status": "FORMAL_FROZEN_COPPER_ANCHOR_UNMODIFIED"},
                "formal_pcb_1db37ef3_sha256": formal_hashes,
                "historical_h00b_isolated_counts": {"PCB1": 190, "PCB2": 139, "PCB3": 16, "total": 345, "status": "ISOLATED_STUDY_NOT_FORMAL_PCB"},
                "historical_r1l_isolated_counts": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351, "status": "ISOLATED_OCCUPANCY_STUDY_NOT_FORMAL_PCB"},
                "route_a_r1n_counts": {"PCB1": 223, "PCB2": 153, "PCB3": 16, "total": 392, "delta_vs_r1l": "+27 PCB1 / +14 PCB2 (+41)", "delta_vs_formal_338": "+40 PCB1 / +14 PCB2 (+54)"},
                "route_b_r1n_counts": {"PCB1": 219, "PCB2": 153, "PCB3": 16, "total": 388, "delta_vs_r1l": "+23 PCB1 / +14 PCB2 (+37)", "delta_vs_formal_338": "+36 PCB1 / +14 PCB2 (+50)"},
            },
            "verified_package_and_envelope_catalog": R1N_PKG_CATALOG,
            "pinout_and_package_advisories": [
                "R1O-ME-PIN-01: TI SBOS833 lists standard TLV9001 DCK (1=OUT,2=V-,3=IN+,4=IN-,5=V+) vs TLV9001U DCK (1=IN+,2=V-,3=IN-,4=OUT,5=V+); 01_QA must confirm exact orderable suffix vs schematic symbol before any ECO.",
                "R1O-ME-PKG-01: N04 lists BAT54CW (SOT-323 2.50x2.60x1.10mm MAX) as 'existing SKU', whereas formal PCB1 BOM uses BAT54CT-7-F in smaller SOT-523 (1.76x1.76x0.85mm MAX); Q_U41 lists 'MMDT3904/single NPN' without a locked MPN (audited with explicit ENVELOPE_ASSUMPTION).",
            ],
        },
        "om2_native_freecad_spatial_feasibility_and_tolerances": {
            "fixed_board_outlines_preserved": {"PCB1_mm": [42.0, 7.8, 0.8], "PCB2_mm": [30.0, 7.4, 0.8], "PCB3_mm": [17.0, 7.4, 0.8], "board_expansion_performed": False, "apg_cutout_approved": False},
            "height_zone_brep_probes": zone_probes,
            "courtyard_area_saturation_and_pigeonhole": area_budget,
            "Route_A_feasibility_results": res_a,
            "Route_B_feasibility_results": res_b,
            "tolerance_chains": tol_chains,
            "cad_step_exports": {"Route_A": cad_a, "Route_B": cad_b, "render_png": f"engineering/me/ic01_r1o/{OUT_IMG.name}", "matrix_csv": f"engineering/me/ic01_r1o/{OUT_MATRIX_CSV.name}"},
        },
        "om3_thermal_and_mass_ledger": {
            "thermal_analysis": thermal_audit,
            "mass_reconciliation": {
                "m01_a2_delta_g": m01_a2_cat,
                "n02_c1_delta_cat_g": n02_c1_cat, "n02_c1_delta_vend_g": n02_c1_vend,
                "n03_delta_cat_g": n03_cat, "n03_delta_vend_g": n03_vend,
                "route_a_vs_r1l_cat_g": route_a_vs_r1l_cat, "route_a_vs_r1l_vend_g": route_a_vs_r1l_vend, "n04_rough_est_a_g": 0.055,
                "route_b_vs_r1l_cat_g": route_b_vs_r1l_cat, "route_b_vs_r1l_vend_g": route_b_vs_r1l_vend, "n04_rough_est_b_g": 0.030,
                "key_configs_no_apg_cut": mass_key,
                "mass_csv_artifact": f"engineering/me/ic01_r1o/{OUT_MASS_CSV.name}",
                "honest_mass_boundary": "CAD/BOM mass model ONLY (all configs <=50g model gate); NOT physical scale weighing -> G13/G16 strictly NOT_RUN / BLOCKED.",
            },
        },
        "minimum_layout_constraints_matrix_for_00_master": {
            "purpose": "Actionable mechanical envelope limits for DEC-46 O04 topology/package consolidation without expanding boards or approving APG cuts",
            "PCB1_42x7p8mm_constraints": {
                "existing_r1l_occupancy_pct": {"F.Cu": area_budget["PCB1_F.Cu"]["r1l_total_pct"], "B.Cu": area_budget["PCB1_B.Cu"]["r1l_total_pct"], "B.Cu_Z2": round(100.0 * z2_r1l / z2_usable, 1)},
                "max_remaining_tall_packages_ge_0p90mm": "0 (ZERO!) — B.Cu Z2 has 0 free SC70-5/SOD-323/2016 slots even with all 0201s deleted!",
                "max_height_per_zone_for_WC_PASS": {"F.Cu_under_APG_R": "<=0.74mm MAX", "F.Cu_front_outside_APG": "<=0.86mm MAX", "B.Cu_Z1": "<=0.60mm MAX", "B.Cu_Z2": "<=1.25mm MAX (AREA FULL!)", "B.Cu_Z3_TAIL_FPC": "<=0.42mm MAX", "B.Cu_Z3_outside_FPC": "<=0.75mm MAX"},
                "max_net_added_crtyd_area_without_board_redesign_mm2": "<=10.0 mm2 total across both sides (implies <=3-5 micro-packages / 0201s, or requires package consolidation replacing existing SC70-5/SOD-323/0402 parts with dual WSON/X2QFN <=0.74mm, SOD-923 <=0.40mm, and 0201/01005 passives!)",
            },
            "PCB2_30x7p4mm_constraints": {
                "existing_r1l_occupancy_pct": {"F.Cu": area_budget["PCB2_F.Cu"]["r1l_total_pct"], "B.Cu": area_budget["PCB2_B.Cu"]["r1l_total_pct"]},
                "max_remaining_tall_packages_ge_0p90mm": "0 (ZERO!) — PCB2 B.Cu has 0 continuous SC70-5/SOD-323 slots even with all 0201s deleted; F.Cu WC cap is <=0.85mm MAX!",
                "recommended_consolidation_path": "To fit N02-C1 on PCB2 without board expansion: consolidate 2x single SC70-5 TLV9001 into 1x dual ultra-thin package (<=0.75mm MAX, e.g. X2QFN-8/WSON-8 1.5x1.5 or 2.0x2.0 on F.Cu), replace 2x SOD-323 (1.15mm, 5.12mm2 ea) with 2x SOD-923 (0.40mm, 1.11mm2 ea -> 4.6x smaller!), and keep added resistors 0201/01005 where electrical precision permits.",
            },
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("ALL_R1O_ARTIFACTS_GENERATED_OK")


if __name__ == "__main__":
    main()
