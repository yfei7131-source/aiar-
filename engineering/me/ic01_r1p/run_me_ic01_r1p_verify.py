#!/usr/bin/env python3
"""
ZYD HALO 04_ME — IC01-R1-P-04 Native FreeCAD 1.1.3 Incremental Mechanical, Spatial, Mass & Thermal Verification
Independently evaluates fixed R1-O MASTER (de4ac840) O04 two candidate options across both power routes:
  - Option 1 (Primary Dual Consolidation): Route A (+30: +20 PCB1 / +10 PCB2) & Route B (+26: +16 PCB1 / +10 PCB2)
  - Option 2 (Retain 4x MCP6566 Fallback): Route A (+32: +21 PCB1 / +11 PCB2) & Route B (+28: +17 PCB1 / +11 PCB2)
All deltas are strictly referenced to R1-L isolated study (196/139/16 = 351 FPs) and NEVER mixed into the
untouched 338-FP formal 3-board PCB baseline (1db37ef3).

Strictly writes ONLY inside engineering/me/ic01_r1p/.
Formal PCBs (338 FPs), historical R1-L/R1-O ME dirs, MASTER R1-O, and mechanical/ are 100% READ-ONLY.
Forced overlap probes are NEVER claimed as placeable. Board expansion and APG cutouts are strictly prohibited.
"""
import csv
import hashlib
import json
import math
import re
import sys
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

OUT_JSON = OUT_DIR / "ME_R1P_PM1_PM2_PM3_VERIFICATION.json"
OUT_CONSTRAINTS_JSON = OUT_DIR / "ME_R1P_MACHINE_CONSTRAINTS.json"
OUT_MATRIX_CSV = OUT_DIR / "R1P_OPTION12_COMPONENT_COLLISION_AND_REWORK_MATRIX.csv"
OUT_MASS_THERMAL_CSV = OUT_DIR / "ME_R1P_MASS_AND_THERMAL_LEDGER.csv"
OUT_IMG = OUT_DIR / "CAD_VIEW_R1P_OPT12_ROUTE_AB_FEASIBILITY.png"

FORMAL_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
R1O_MASTER_COMMIT = "de4ac840a319fb5150e04a3e9730ec09775adf04"
R1O_ME_COMMIT = "24c76c2fa22f4294f14589c6d8e41b2c427d53ab"
H00B_COMMIT = "cd3015648d24e9dcad156cdf813907c7d0162c7d"

FORMAL_PCB_PATHS = {
    "PCB1": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}

BOARD_DIMS = {"PCB1": (42.0, 7.8), "PCB2": (30.0, 7.4), "PCB3": (17.0, 7.4)}
VOL_THRESH = 1e-3  # 0.001 mm^3

# =============================================================================
# PM1 VERIFIED PACKAGE ENVELOPES (Distinguishing VENDOR_SPEC vs UNVERIFIED_MPN vs ENVELOPE_ASSUMPTION)
# =============================================================================
R1P_PKG_CATALOG = {
    "WSON8_TLV9002": {
        "mpn": "TI TLV9002IDSGR",
        "pkg": "8-WSON (DSG0008A, 0.50mm pitch + EPAD)",
        "pins": 8,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.10, 2.10),
        "pad": (2.30, 2.00),
        "crt": (2.50, 2.50),
        "h_nom": 0.75,
        "h_max": 0.80,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "TI SBOS833 DSG0008A (1=OUTA,2=INA-,3=INA+,4=V-,5=INB+,6=INB-,7=OUTB,8=V+, EPAD=V-); R1P-ME-DUAL-01: single shared V+ pin couples RB+RR (PCB1) & LB+LR (PCB2) branches across 3.75-3.90mm span!",
        "source": "TI SBOS833 DSG0008A: 2.00+-0.10 x 2.00+-0.10mm -> 2.10x2.10x0.80mm MAX, 0.50mm pitch, EPAD ~1.0x1.6mm, IPC CrtYd 2.50x2.50mm, ~7.6-8.0mg",
    },
    "DFN8_MCP6567_O04_CLAIMED": {
        "mpn": "Microchip MCP6567T-E/MF (NON-STANDARD MPN IN DS20002143!)",
        "pkg": "8-DFN 2.0x3.0mm (O04 claimed; real DS20002143 MCP6567 = 8-MSOP/8-SOIC!)",
        "pins": 8,
        "btc_epad": True,
        "envelope_basis": "O04_CLAIMED_UNVERIFIED_MPN_SENSITIVITY_MSOP8_AUDITED",
        "body": (2.10, 3.10),
        "pad": (2.20, 3.20),
        "crt": (2.40, 3.50),
        "h_nom": 0.85,
        "h_max": 0.90,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0140,
        "mass_vend_g": 0.0140,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "R1P-ME-PKG-01 CRITICAL: Microchip DS20002143 lists MCP6567 ONLY in 8-MSOP (-E/MS: 3.10x5.10x1.10mm MAX, 19.60mm2 CrtYd!) and 8-SOIC (-E/SN); MF is NOT an orderable MCP6567 2x3mm DFN SKU! Audited at O04 claimed 2x3x0.90mm DFN + MSOP-8 sensitivity. Also R1P-ME-DUAL-01 single VDD couples RB+RR / LB+LR!",
        "source": "O04 claimed 8-DFN 2.00x3.00x0.90mm MAX (CrtYd 2.40x3.50=8.40mm2, ~14mg); Microchip DS20002143 real MCP6567T-E/MS 8-MSOP is 3.10x5.10x1.10mm MAX (~24mg)",
    },
    "MSOP8_MCP6567_REAL_DS20002143": {
        "mpn": "Microchip MCP6567T-E/MS (Real DS20002143 orderable dual OD comparator)",
        "pkg": "8-MSOP (3.0x4.9mm span, 0.65mm pitch)",
        "pins": 8,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (3.10, 5.10),
        "pad": (3.10, 5.20),
        "crt": (3.50, 5.60),
        "h_nom": 0.95,
        "h_max": 1.10,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0240,
        "mass_vend_g": 0.0240,
        "rework_keepout_radial_mm": 0.80,
        "pinout_note": "Real DS20002143 smallest MCP6567 package (8-MSOP -E/MS): 19.60mm2 CrtYd & 1.10mm MAX — 2.33x larger than O04 claimed 8-DFN!",
        "source": "Microchip DS20002143 8-MSOP (C04-118): D_max=3.10, E_max=5.10, A_max=1.10mm MAX, ~24mg",
    },
    "SOT363_BAS16DW": {
        "mpn": "Diodes Inc BAS16DW-7-F / Nexperia BAS16DW",
        "pkg": "SOT-363 (SC-88 / 6-lead dual isolated diode)",
        "pins": 6,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_CORRECTED_FROM_O04",
        "body": (2.20, 2.40),
        "pad": (2.20, 2.50),
        "crt": (2.36, 2.60),
        "h_nom": 0.95,
        "h_max": 1.10,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0060,
        "mass_vend_g": 0.0060,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "R1P-ME-PKG-02 CRITICAL CORRECTION: O04 quoted 0.95mm (typ A2!) as MAX; true Diodes DS30114 / Nexperia SOT363 A_max = 1.10mm MAX (A2_max=1.00 + A1_max=0.10mm), span 2.20x2.40mm, CrtYd 2.36x2.60=6.14mm2. Electrically isolated dual diode (6 pins: A1/K1, A2/K2).",
        "source": "Diodes Inc DS30114 & Nexperia SOT363 datasheet: D_max=2.20, HE_max=2.40, A_max=1.10mm MAX (0.95mm typ), ~6.0mg",
    },
    "WSON6_TPS3808G12": {
        "mpn": "TI TPS3808G12DRVR (replaces U40 TPS3897 + 3 passives)",
        "pkg": "6-WSON (DRV0006A, 0.65mm pitch + EPAD)",
        "pins": 6,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.10, 2.10),
        "pad": (2.20, 2.20),
        "crt": (2.50, 2.50),
        "h_nom": 0.75,
        "h_max": 0.80,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0100,
        "mass_vend_g": 0.0100,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "R1P-ME-PKG-03: Identical 6-WSON DRV0006A footprint to U39 TPS3808G25DRVR (2.50x2.50=6.25mm2, 2.27x larger & +0.20mm taller than removed 6-USON TPS3897!). CANNOT stay at old U40 Z3 slot (37.25,6.67) because 0.80mm MAX fails Z3 SPK_R WC (<=0.75mm)! Also 10.0mg vs 2.5-3.0mg USON (+6.1mg net, NOT -1.0mg!).",
        "source": "TI SBVS050 Rev. N DRV0006A: 2.00+-0.10 x 2.00+-0.10mm -> 2.10x2.10x0.80mm MAX, EPAD ~1.0x1.3mm, 10.0mg",
    },
    "IND_2016": {
        "mpn": "Murata DFE201610E-2R2M=P2",
        "pkg": "2016 (0806M) Power Inductor",
        "pins": 2,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.10, 1.70),
        "pad": (2.30, 1.80),
        "crt": (2.60, 2.10),
        "h_nom": 0.90,
        "h_max": 1.00,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0151,
        "mass_vend_g": 0.0151,
        "rework_keepout_radial_mm": 0.80,
        "pinout_note": "2-pin Route A 1.8V buck inductor (1.00mm MAX -> confined to PCB1 B.Cu Z2; fails F.Cu APG_R & F.Cu front WC)",
        "source": "Murata DFE201610E-2R2M=P2 datasheet: 2.10x1.70x1.00mm MAX, 15.1mg",
    },
    "SOT563_TPS62A01": {
        "mpn": "TI TPS62A01DRLR (Route A in-place U5 swap)",
        "pkg": "SOT-563 (DRL0006A)",
        "pins": 6,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (1.60, 1.60),
        "pad": (1.60, 1.80),
        "crt": (1.76, 2.06),
        "h_nom": 0.55,
        "h_max": 0.60,
        "solder_wc": 0.050,
        "mass_cat_g": 0.0030,
        "mass_vend_g": 0.0030,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "6-pin DRL replaces 4-pin X2SON-4 LP5907 at U5 (18.60,3.55); 0deg overlaps U4 (-0.060mm CrtYd), 90deg overlaps 2x 0201s",
        "source": "TI TPS62A01 DRL0006A datasheet: 1.60x1.60x0.60mm MAX, 3.0mg",
    },
    "SC70_5_TLV333": {
        "mpn": "TI TLV333IDCKR (unchanged from R1-N N03)",
        "pkg": "SC70-5 (DCK0005A)",
        "pins": 5,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.20, 2.40),
        "pad": (2.20, 2.50),
        "crt": (2.36, 2.60),
        "h_nom": 0.95,
        "h_max": 1.10,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0060,
        "mass_vend_g": 0.0060,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "Unchanged from R1-N N03 (1.10mm MAX -> strictly confined to PCB1 B.Cu Z2)",
        "source": "TI SBOS751 DCK0005A: 2.20x2.40x1.10mm MAX, 6.0mg",
    },
    "SOT_323_BAT54CW": {
        "mpn": "BAT54CW (unchanged from R1-N N03; R1O-ME-PKG-01 OPEN)",
        "pkg": "SOT-323 (SC70-3)",
        "pins": 3,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (2.20, 2.20),
        "pad": (2.20, 2.30),
        "crt": (2.50, 2.60),
        "h_nom": 0.95,
        "h_max": 1.10,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0060,
        "mass_vend_g": 0.0060,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "R1O-ME-PKG-01 RETAINED: O04 still cites BAT54CW SOT-323 (1.10mm MAX -> Z2 only) instead of existing PCB1 BAT54CT SOT-523 (0.85mm MAX)!",
        "source": "Diodes Inc SOT-323 datasheet: 2.20x2.20x1.10mm MAX, 6.0mg",
    },
    "SOT_363_Q_U41": {
        "mpn": "MMDT3904 / single NPN (MPN still unlocked in R1-O O04)",
        "pkg": "SOT-363 (conservative envelope)",
        "pins": 6,
        "btc_epad": False,
        "envelope_basis": "ENVELOPE_ASSUMPTION",
        "body": (2.20, 2.40),
        "pad": (2.20, 2.50),
        "crt": (2.36, 2.60),
        "h_nom": 0.95,
        "h_max": 1.10,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0060,
        "mass_vend_g": 0.0030,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "ENVELOPE_ASSUMPTION retained from R1-O: unlocked MPN audited at MMDT3904 SOT-363 1.10mm MAX (6.0mg cat / 3.0mg single-NPN ref)",
        "source": "Diodes Inc MMDT3904 SOT-363 conservative envelope: 2.20x2.40x1.10mm MAX",
    },
    "PASSIVE_0402": {
        "mpn": "Yageo RT0402 0.1% / multi-source 0402 (incl. 184k / 680pF C0G)",
        "pkg": "0402 (1005M)",
        "pins": 2,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (1.05, 0.55),
        "pad": (1.48, 0.56),
        "crt": (1.64, 0.72),
        "h_nom": 0.35,
        "h_max": 0.40,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0020,
        "mass_vend_g": 0.0007,
        "rework_keepout_radial_mm": 0.35,
        "pinout_note": "2-pin SMD 0402 (O04-CHG-04 value tune 184k / 680pF C0G = 0 FP delta; 0.40mm MAX fits all non-keepout zones)",
        "source": "Yageo RT0402 / Susumu RG1005P conservative 1.05x0.55x0.40mm MAX",
    },
    "PASSIVE_0201": {
        "mpn": "Yageo RC0201 / Murata GRM033 0201",
        "pkg": "0201 (0603M)",
        "pins": 2,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC",
        "body": (0.63, 0.33),
        "pad": (0.86, 0.32),
        "crt": (1.02, 0.48),
        "h_nom": 0.30,
        "h_max": 0.35,
        "solder_wc": 0.050,
        "mass_cat_g": 0.0003,
        "mass_vend_g": 0.0003,
        "rework_keepout_radial_mm": 0.25,
        "pinout_note": "2-pin SMD 0201 R/C (0.35mm MAX fits all non-keepout zones)",
        "source": "Yageo RC0201 / Murata GRM033 conservative 0.63x0.33x0.35mm MAX",
    },
}

# =============================================================================
# EXACT PER-OPTION BOARD ITEM LISTS (STRICTLY RELATIVE TO R1-L 196/139/16 = 351)
# =============================================================================
# PCB1 base items common to Option 1 & Option 2 (before MCP6567 and before M01-A2)
PCB1_O04_CORE_22 = [
    # O01-C1 consolidated servo & dual diode (RB/RR centroid ~ (26.05, 4.00))
    ("U_SRV_R", "O01-C1", "WSON8_TLV9002", "B.Cu", (26.05, 4.00)),
    ("D_ISO_R", "O01-C1", "SOT363_BAS16DW", "B.Cu", (26.05, 4.00)),
    # O01-C1 8x 0402 & 2x 0201 (RB & RR)
    ("R_FPT_RB", "O01-C1", "PASSIVE_0402", "F.Cu", (26.05, 2.05)),
    ("R_FPB_RB", "O01-C1", "PASSIVE_0402", "F.Cu", (26.05, 2.05)),
    ("R_FMT_RB", "O01-C1", "PASSIVE_0402", "B.Cu", (26.05, 2.05)),
    ("R_FMB_RB", "O01-C1", "PASSIVE_0402", "B.Cu", (26.05, 2.05)),
    ("R_FPT_RR", "O01-C1", "PASSIVE_0402", "F.Cu", (26.05, 5.95)),
    ("R_FPB_RR", "O01-C1", "PASSIVE_0402", "F.Cu", (26.05, 5.95)),
    ("R_FMT_RR", "O01-C1", "PASSIVE_0402", "B.Cu", (26.05, 5.95)),
    ("R_FMB_RR", "O01-C1", "PASSIVE_0402", "B.Cu", (26.05, 5.95)),
    ("R_COMP_RB", "O01-C1", "PASSIVE_0201", "B.Cu", (26.05, 2.05)),
    ("R_COMP_RR", "O01-C1", "PASSIVE_0201", "B.Cu", (26.05, 5.95)),
    # O02 U40 replacement (TPS3808G12DRVR 6-WSON 0.80mm -> target near U12/U40/U39)
    ("U40_G12", "O02", "WSON6_TPS3808G12", "B.Cu", (30.50, 5.50)),
    # N03 retained (9 FPs)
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

PCB1_OPT1_CMP_1 = [("U_CMP_R", "O01-C1", "DFN8_MCP6567_O04_CLAIMED", "B.Cu", (26.05, 4.00))]
PCB1_M01A2_EXTRA_4 = [
    ("L_1V8", "M01-A2", "IND_2016", "B.Cu", (18.60, 3.55)),
    ("R_1V8_FB1", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("R_1V8_FB2", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("C_1V8_FF", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
]

PCB2_O04_CORE_12 = [
    # Note: U_SRV_L (0.80mm MAX) actually PASSES PCB2 F.Cu APG_L WC (<=0.85mm)! Prefer F.Cu or B.Cu (solver tests BOTH!)
    ("U_SRV_L", "O01-C1", "WSON8_TLV9002", "F.Cu", (19.90, 3.68)),
    ("D_ISO_L", "O01-C1", "SOT363_BAS16DW", "B.Cu", (19.90, 3.68)),
    ("R_FPT_LB", "O01-C1", "PASSIVE_0402", "B.Cu", (19.90, 1.80)),
    ("R_FPB_LB", "O01-C1", "PASSIVE_0402", "B.Cu", (19.90, 1.80)),
    ("R_FMT_LB", "O01-C1", "PASSIVE_0402", "F.Cu", (19.90, 1.80)),
    ("R_FMB_LB", "O01-C1", "PASSIVE_0402", "F.Cu", (19.90, 1.80)),
    ("R_FPT_LR", "O01-C1", "PASSIVE_0402", "B.Cu", (19.90, 5.55)),
    ("R_FPB_LR", "O01-C1", "PASSIVE_0402", "B.Cu", (19.90, 5.55)),
    ("R_FMT_LR", "O01-C1", "PASSIVE_0402", "F.Cu", (19.90, 5.55)),
    ("R_FMB_LR", "O01-C1", "PASSIVE_0402", "F.Cu", (19.90, 5.55)),
    ("R_COMP_LB", "O01-C1", "PASSIVE_0201", "B.Cu", (19.90, 1.80)),
    ("R_COMP_LR", "O01-C1", "PASSIVE_0201", "B.Cu", (19.90, 5.55)),
]
PCB2_OPT1_CMP_1 = [("U_CMP_L", "O01-C1", "DFN8_MCP6567_O04_CLAIMED", "B.Cu", (19.90, 3.68))]

# Exact removals from R1-L isolated baseline per option
REMOVED_R1L_OPT1 = {
    "PCB1": {"U15", "U18", "U40", "R_U40_1", "R_U40_2", "C_U40_CT", "C_BP_RR"},  # -7 FPs
    "PCB2": {"U31", "U34", "C_BP_LR"},  # -3 FPs
}
REMOVED_R1L_OPT2 = {
    "PCB1": {"U40", "R_U40_1", "R_U40_2", "C_U40_CT", "C_BP_RR"},  # -5 FPs (keeps U15, U18)
    "PCB2": {"C_BP_LR"},  # -1 FP (keeps U31, U34)
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def height_valid(bid, lay, x, y, chx, chy, h_max):
    """Exact height-zone WC validity derived from FreeCAD B-Rep clearances + linear WC stackup (no APG cut, no board expansion)."""
    bl, bw = BOARD_DIMS[bid]
    if (x - chx) < 0.17 or (bl - (x + chx)) < 0.17 or (y - chy) < 0.17 or (bw - (y + chy)) < 0.17:
        return False
    if bid == "PCB1":
        # Hinge keepout & mounting hole
        if (x - chx) < 5.0 and (y - chy) < 3.8:
            return False
        if math.hypot(x - 35.15, y - 2.10) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "F.Cu":
            if (x + chx) > 6.5 and h_max > 0.74:
                return False  # Under APG_R: 1.070mm nom -> <=0.74mm MAX WC
            if h_max > 0.86:
                return False  # Front rigid Outer_Body_R: 1.200mm nom -> <=0.86mm MAX WC
        else:
            if (x - chx) < 12.0 and h_max > 0.60:
                return False  # B.Cu Z1 HINGE_FPC_DYN_R: <=0.60mm MAX WC
            if (x + chx) > 31.5:
                if (y + chy) > 2.3 and (y - chy) < 5.5 and h_max > 0.42:
                    return False  # B.Cu Z3 TAIL_FPC_10P_R: <=0.42mm MAX WC
                if h_max > 0.75:
                    return False  # B.Cu Z3 SPK_R: 1.050mm nom -> <=0.75mm MAX WC (blocks 0.80mm U40_G12!)
            if h_max > 1.25:
                return False  # B.Cu Z2 Skin_Liner_R: 2.810mm nom
    else:
        if math.hypot(x - 23.0, y - 2.1) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "F.Cu" and h_max > 0.85:
            return False  # PCB2 F.Cu APG_L: 1.220mm nom -> <=0.85mm MAX WC (TLV9002 0.80mm PASSES!)
        if lay == "B.Cu" and h_max > 1.25:
            return False
    return True


def main():
    fc_ver = ".".join(FreeCAD.Version()[:3])
    occ_ver = Part.OCC_VERSION
    fcstd_sha = sha256_bytes(FCSTD_PATH.read_bytes())
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))["pcb_footprint_packages"]
    mod_cache = r1l.load_mod_cache_from_git(H00B_COMMIT, r1l.H00B_FP_PREFIX)

    # 1. Verify untouched formal 338-FP PCB baseline (1db37ef3) SEPARATELY
    formal_counts, formal_hashes = {}, {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        raw = r1l.git_show(FORMAL_COMMIT, FORMAL_PCB_PATHS[bid])
        formal_hashes[bid] = sha256_bytes(raw)
        formal_counts[bid] = len(r1l.parse_kicad_pcb_text(raw.decode("utf-8")))
    assert sum(formal_counts.values()) == 338, f"Formal PCB mismatch: {formal_counts}"

    h00b_boards = {b: r1l.parse_kicad_pcb_text(r1l.git_show(H00B_COMMIT, r1l.H00B_PCB_PATHS[b]).decode("utf-8")) for b in ("PCB1", "PCB2", "PCB3")}
    o01_json = json.loads(r1l.git_show(R1O_MASTER_COMMIT, "engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json").decode("utf-8"))
    o03_json = json.loads(r1l.git_show(R1O_MASTER_COMMIT, "engineering/master_r5_r6_r3/ic01_r1o_closure/O03_INDEPENDENT_ENERGY_LEDGER.json").decode("utf-8"))
    o04_json = json.loads(r1l.git_show(R1O_MASTER_COMMIT, "engineering/master_r5_r6_r3/ic01_r1o_closure/O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json").decode("utf-8"))

    print(f"=== IC01-R1-P-04 NATIVE FREECAD {fc_ver} (OCC {occ_ver}) OPTION 1 & OPTION 2 FEASIBILITY SUITE ===")
    print(f"FIXED_MASTER_CAD_SHA256={fcstd_sha}")
    print(f"FORMAL_PCB_1db37ef3_COUNTS={formal_counts} (Total=338) — STRICTLY SEPARATED FROM R1-L & R1-O STUDIES")

    # Open fixed Master CAD (READ-ONLY)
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

    # Reconstruct exact R1-L isolated baseline (196 PCB1 / 139 PCB2 / 16 PCB3 = 351)
    r1l_rows = {"PCB1": {}, "PCB2": {}}
    with open(R1L_CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            r1l_rows[row["board"]][row["ref"]] = row

    def get_fp_box(fpid):
        base = mod_cache.get(fpid) or mod_cache[fpid.split(":")[-1]]
        pkg = r1l.resolve_pkg(cat, fpid)
        bx, by, hz = float(pkg["body_x_mm"]), float(pkg["body_y_mm"]), float(pkg.get("mated_stack_height_z_mm", pkg["height_z_mm"]))
        return {"body": (bx, by), "pad": (max(base["pad"][0], bx), max(base["pad"][1], by)), "crt": (max(base["crt"][0], bx + 0.16), max(base["crt"][1], by + 0.16)), "h_max": hz, "style": pkg.get("style", "qfn")}

    r1l_base_boards = {"PCB1": {}, "PCB2": {}}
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
                    box = {"body": (2.20, 2.40), "pad": (2.20, 2.50), "crt": (2.36, 2.60), "h_max": 1.00, "style": "sot"}; is_0201 = False
                elif ref.startswith("TP_"):
                    box = get_fp_box(fp["footprint"]); is_0201 = False
                else:
                    box = {"body": (0.63, 0.33), "pad": (0.86, 0.32), "crt": (1.02, 0.48), "h_max": 0.35, "style": "chip"}; is_0201 = True
                r1l_base_boards[bid][ref] = {"ref": ref, "layer": lay, "x": x, "y": y, "rot": rot, "box": box, "is_0201": is_0201, "fp": fp["footprint"]}
            else:
                box = get_fp_box(fp["footprint"])
                r1l_base_boards[bid][ref] = {"ref": ref, "layer": fp["layer"], "x": fp["x_mm"], "y": fp["y_mm"], "rot": fp["rot_deg"], "box": box, "is_0201": ("0201" in fp["footprint"]), "fp": fp["footprint"]}
        if bid == "PCB1":
            for ref, ov in r1l_rows["PCB1"].items():
                if ref not in r1l_base_boards["PCB1"]:
                    sp = r1l.K02B_K03D_SPECS[ref]
                    box = {"body": (sp["bx_max"], sp["by_max"]), "pad": sp["pad"], "crt": sp["crt"], "h_max": sp["h_max"], "style": "qfn" if ref in ("U39", "U40") else "chip"}
                    r1l_base_boards["PCB1"][ref] = {"ref": ref, "layer": ov["study_layer"], "x": float(ov["study_x_mm"]), "y": float(ov["study_y_mm"]), "rot": float(ov["study_rot_deg"]), "box": box, "is_0201": sp["pkg"].startswith("0201"), "fp": sp["pkg"]}

    assert len(r1l_base_boards["PCB1"]) == 196 and len(r1l_base_boards["PCB2"]) == 139
    print(f"R1L_ISOLATED_BASE_COUNTS | PCB1=196 PCB2=139 PCB3={len(h00b_boards['PCB3'])} Total=351")

    # =========================================================================
    # PM2 PART 1: EXACT 3D B-REP HEIGHT-ZONE PROBES FOR NEW O04 PACKAGES
    # =========================================================================
    zone_probes = {}
    for lbl, bid, lay, x, y, (bx, by, hz) in (
        ("PCB1_F_Cu_APG_WSON8_0p80", "PCB1", "F.Cu", 26.0, 4.0, (2.10, 2.10, 0.80)),
        ("PCB1_F_Cu_FRONT_WSON8_0p80", "PCB1", "F.Cu", 4.5, 5.8, (2.10, 2.10, 0.80)),
        ("PCB1_F_Cu_APG_DFN8_0p90", "PCB1", "F.Cu", 26.0, 4.0, (2.10, 3.10, 0.90)),
        ("PCB1_F_Cu_FRONT_DFN8_0p90", "PCB1", "F.Cu", 4.5, 5.8, (2.10, 3.10, 0.90)),
        ("PCB1_F_Cu_APG_BAS16DW_1p10", "PCB1", "F.Cu", 26.0, 4.0, (2.20, 2.40, 1.10)),
        ("PCB1_B_Cu_Z3_U40G12_0p80", "PCB1", "B.Cu", 37.25, 6.50, (2.10, 2.10, 0.80)),
        ("PCB1_B_Cu_Z2_DFN8_0p90", "PCB1", "B.Cu", 26.0, 4.0, (2.10, 3.10, 0.90)),
        ("PCB1_B_Cu_Z2_WSON8_0p80", "PCB1", "B.Cu", 26.0, 4.0, (2.10, 2.10, 0.80)),
        ("PCB1_B_Cu_Z2_BAS16DW_1p10", "PCB1", "B.Cu", 26.0, 4.0, (2.20, 2.40, 1.10)),
        ("PCB2_F_Cu_APG_WSON8_0p80", "PCB2", "F.Cu", 19.9, 3.7, (2.10, 2.10, 0.80)),
        ("PCB2_F_Cu_APG_DFN8_0p90", "PCB2", "F.Cu", 19.9, 3.7, (2.10, 3.10, 0.90)),
        ("PCB2_F_Cu_APG_BAS16DW_1p10", "PCB2", "F.Cu", 19.9, 3.7, (2.20, 2.40, 1.10)),
        ("PCB2_B_Cu_Z2_DFN8_0p90", "PCB2", "B.Cu", 19.9, 3.7, (2.10, 3.10, 0.90)),
        ("PCB2_B_Cu_Z2_BAS16DW_1p10", "PCB2", "B.Cu", 19.9, 3.7, (2.20, 2.40, 1.10)),
    ):
        loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
        w = bld.map_pcb_local_to_world(loc, bid, x, y, 0.0, lay)
        res = sorted([(r1l.min_dist(w, mech_objs[m]), r1l.common_vol(w, mech_objs[m]), m) for m in mech_targets[bid]])
        if bid == "PCB2":
            res.append((r1l.min_dist(w, bat_l_142), r1l.common_vol(w, bat_l_142), "BAT_L_PACK142"))
            res.sort()
        zone_probes[lbl] = {
            "board": bid, "layer": lay, "xy_mm": [x, y], "dims_mm": [bx, by, hz],
            "nearest_mech": res[0][2], "dist_mm": round(res[0][0], 3), "clash_vol_mm3": round(res[0][1], 5),
            "second_mech": res[1][2], "second_dist_mm": round(res[1][0], 3),
        }
        print(f"  ZONE_PROBE {lbl:30s}: 1st={res[0][2]:26s} d={res[0][0]:.3f}mm v={res[0][1]:.5f}")

    # =========================================================================
    # PM2 PART 2: EVALUATE ALL 4 OPTIONS (Opt1-A, Opt1-B, Opt2-A, Opt2-B)
    # =========================================================================
    configs = [
        ("Opt1_RouteA", "Option_1_Primary", "Route_A_100mW", REMOVED_R1L_OPT1, PCB1_M01A2_EXTRA_4 + PCB1_OPT1_CMP_1 + PCB1_O04_CORE_22, PCB2_OPT1_CMP_1 + PCB2_O04_CORE_12, True, 30, 20, 10),
        ("Opt1_RouteB", "Option_1_Primary", "Route_B_80mW", REMOVED_R1L_OPT1, PCB1_OPT1_CMP_1 + PCB1_O04_CORE_22, PCB2_OPT1_CMP_1 + PCB2_O04_CORE_12, False, 26, 16, 10),
        ("Opt2_RouteA", "Option_2_Fallback", "Route_A_100mW", REMOVED_R1L_OPT2, PCB1_M01A2_EXTRA_4 + PCB1_O04_CORE_22, PCB2_O04_CORE_12, True, 32, 21, 11),
        ("Opt2_RouteB", "Option_2_Fallback", "Route_B_80mW", REMOVED_R1L_OPT2, PCB1_O04_CORE_22, PCB2_O04_CORE_12, False, 28, 17, 11),
    ]

    z2_usable = (31.5 - 12.0) * (7.8 - 0.5)
    pcb1_usable = (42.0 - 0.5) * (7.8 - 0.5) - (5.0 * 3.8 + math.pi * 0.85 ** 2)
    pcb2_usable = (30.0 - 0.5) * (7.4 - 0.5) - (math.pi * 0.85 ** 2)
    fcu_front_usable = (6.5 - 0.25) * (7.8 - 0.5) - (5.0 * 3.8)  # x in [0.25, 6.5] outside hinge keepout!

    all_option_results = {}
    all_csv_rows = []
    all_shapes_store = {}
    all_post_base_store = {}

    for cfg_key, opt_lbl, rte_lbl, rem_map, p1_items, p2_items, include_u5_swap, exp_tot, exp_p1, exp_p2 in configs:
        net_p1 = len(p1_items) - len(rem_map["PCB1"])
        net_p2 = len(p2_items) - len(rem_map["PCB2"])
        assert net_p1 == exp_p1 and net_p2 == exp_p2 and (net_p1 + net_p2) == exp_tot, f"Delta mismatch {cfg_key}: {net_p1}/{net_p2}"

        # Build post-removal R1-L base for this exact option
        post_base = {
            bid: {r: dict(v) for r, v in r1l_base_boards[bid].items() if r not in rem_map[bid]}
            for bid in ("PCB1", "PCB2")
        }
        all_post_base_store[cfg_key] = post_base

        # Build 3D shapes for post-removal R1-L baseline
        base_3d = {"PCB1": {}, "PCB2": {}}
        for bid in ("PCB1", "PCB2"):
            for ref, it in post_base[bid].items():
                if ref.startswith(("TP_", "H_")) or it["box"].get("style") == "npth_hole":
                    continue
                bx, by = it["box"]["body"]
                hz = it["box"]["h_max"]
                loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
                base_3d[bid][ref] = bld.map_pcb_local_to_world(loc, bid, it["x"], it["y"], it["rot"], it["layer"])

        # Exact area saturation & mathematical lower-bound proof for this option
        z2_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5)
        z2_base_non0 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5 and not it["is_0201"])
        fcu_front_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "F.Cu" and it["x"] <= 6.5)

        p1_z2_strict = [x for x in p1_items if R1P_PKG_CATALOG[x[2]]["h_max"] > 0.86]
        p1_z2_or_front = [x for x in p1_items if 0.74 < R1P_PKG_CATALOG[x[2]]["h_max"] <= 0.86]
        p1_z2_strict_mm2 = sum(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1] for x in p1_z2_strict)
        p1_z2_or_front_mm2 = sum(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1] for x in p1_z2_or_front)
        p1_all_added_mm2 = sum(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1] for x in p1_items)

        p2_bcu_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB2"].values() if it["layer"] == "B.Cu")
        p2_fcu_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB2"].values() if it["layer"] == "F.Cu")
        p2_bcu_strict = [x for x in p2_items if R1P_PKG_CATALOG[x[2]]["h_max"] > 0.85]
        p2_bcu_strict_mm2 = sum(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1] for x in p2_bcu_strict)
        p2_all_added_mm2 = sum(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1] for x in p2_items)

        # MSOP-8 sensitivity if real DS20002143 MCP6567T-E/MS replaces claimed 8-DFN in Option 1
        msop_delta_mm2 = (3.50 * 5.60 - 2.40 * 3.50) if opt_lbl == "Option_1_Primary" else 0.0

        area_proof = {
            "PCB1_B_Cu_Z2_usable_mm2": round(z2_usable, 2),
            "PCB1_B_Cu_Z2_post_removal_base_mm2": round(z2_base_crt, 2),
            "PCB1_B_Cu_Z2_post_removal_base_pct": round(100.0 * z2_base_crt / z2_usable, 1),
            "PCB1_B_Cu_Z2_post_removal_non0201_mm2": round(z2_base_non0, 2),
            "PCB1_strict_Z2_only_count": len(p1_z2_strict),
            "PCB1_strict_Z2_only_mm2": round(p1_z2_strict_mm2, 2),
            "PCB1_Z2_with_strict_only_pct": round(100.0 * (z2_base_crt + p1_z2_strict_mm2) / z2_usable, 1),
            "PCB1_Z2_with_strict_only_non0201_pct": round(100.0 * (z2_base_non0 + p1_z2_strict_mm2) / z2_usable, 1),
            "PCB1_0p80mm_WSON_count_Z2_or_FCuFront": len(p1_z2_or_front),
            "PCB1_0p80mm_WSON_mm2": round(p1_z2_or_front_mm2, 2),
            "PCB1_Z2_if_all_gt0p74mm_in_Z2_pct": round(100.0 * (z2_base_crt + p1_z2_strict_mm2 + p1_z2_or_front_mm2) / z2_usable, 1),
            "PCB1_Z2_if_real_MSOP8_MCP6567_pct": round(100.0 * (z2_base_crt + p1_z2_strict_mm2 + p1_z2_or_front_mm2 + msop_delta_mm2) / z2_usable, 1),
            "PCB1_FCu_front_usable_mm2": round(fcu_front_usable, 2),
            "PCB1_FCu_front_base_mm2": round(fcu_front_base_crt, 2),
            "PCB1_FCu_front_base_pct": round(100.0 * fcu_front_base_crt / fcu_front_usable, 1),
            "PCB1_both_sides_usable_mm2": round(2.0 * pcb1_usable, 2),
            "PCB1_both_sides_post_add_pct": round(100.0 * (sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values()) + p1_all_added_mm2) / (2.0 * pcb1_usable), 1),
            "PCB2_B_Cu_usable_mm2": round(pcb2_usable, 2),
            "PCB2_B_Cu_post_removal_base_mm2": round(p2_bcu_base_crt, 2),
            "PCB2_B_Cu_post_removal_base_pct": round(100.0 * p2_bcu_base_crt / pcb2_usable, 1),
            "PCB2_B_Cu_strict_tall_count": len(p2_bcu_strict),
            "PCB2_B_Cu_strict_tall_mm2": round(p2_bcu_strict_mm2, 2),
            "PCB2_B_Cu_with_strict_tall_pct": round(100.0 * (p2_bcu_base_crt + p2_bcu_strict_mm2) / pcb2_usable, 1),
            "PCB2_F_Cu_post_removal_base_pct": round(100.0 * p2_fcu_base_crt / pcb2_usable, 1),
            "PCB2_both_sides_post_add_pct": round(100.0 * (p2_bcu_base_crt + p2_fcu_base_crt + p2_all_added_mm2) / (2.0 * pcb2_usable), 1),
        }

        # Run real 2D/3D placement solver (tallest/largest first for true geometric best-effort packing — NO artificial order penalty!)
        doc_out = FreeCAD.newDocument(f"HALO_R1P_{cfg_key}_Isolated")
        export_objs = []

        def add_feat(name, shp):
            obj = doc_out.addObject("Part::Feature", name)
            obj.Shape = shp
            export_objs.append(obj)

        for cname in (
            "PCB1_Right_Main_6L_0p8mm", "PCB2_Left_Sub_6L_0p8mm",
            "Thermal_APG_Spreader_R", "Thermal_Skin_Liner_R", "TAIL_FPC_10P_R", "SPK_R_0712_SLIM_INTERIM", "HINGE_FPC_DYN_R",
            "Thermal_APG_Spreader_L", "Thermal_Skin_Liner_L", "L_QR_FPC_8P_L", "SPK_L_0712_SLIM_INTERIM", "HINGE_FPC_DYN_L",
        ):
            if cname in mech_objs:
                add_feat(f"CTX_{cname}", mech_objs[cname].copy())
        add_feat("CTX_BAT_L_PACK142", bat_l_142.copy())

        for bid, refs in (
            ("PCB1", ["U1", "U4", "U5", "U15", "U18", "U19", "U38", "U39", "Q3", "Q4", "U12", "J_FPC_R2", "J_TAIL_1", "TH_SKIN_R"]),
            ("PCB2", ["U29", "U30", "U31", "U32", "U33", "U34", "Q7", "Q8", "J_FPC_L1", "TH_SKIN_L"]),
        ):
            for r in refs:
                if r in base_3d[bid]:
                    add_feat(f"BASE_{bid}_{r}", base_3d[bid][r].copy())

        res_by_board = {}
        shapes_this_opt = {"PCB1": {}, "PCB2": {}}

        for bid, item_list in (("PCB1", p1_items), ("PCB2", p2_items)):
            bl, bw = BOARD_DIMS[bid]
            # Sort solver order: largest courtyard & tallest packages FIRST so small passives never block large ICs!
            sorted_items = sorted(item_list, key=lambda x: (-R1P_PKG_CATALOG[x[2]]["h_max"], -(R1P_PKG_CATALOG[x[2]]["crt"][0] * R1P_PKG_CATALOG[x[2]]["crt"][1])))

            def run_solver(strip_0201: bool, allow_0_90_180_270: bool = True):
                obs = {r: dict(v) for r, v in post_base[bid].items() if not (strip_0201 and v["is_0201"])}
                placed, failed = {}, []
                for ref, mod_tag, pk, pref_lay, tgt in sorted_items:
                    sp = R1P_PKG_CATALOG[pk]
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
                return placed, failed, obs

            pl_real, fl_real, obs_real = run_solver(strip_0201=False)
            pl_upper, fl_upper, _ = run_solver(strip_0201=True)

            # Real 3D B-Rep check for EVERY item (placed = verify ZERO clash; failed = forced probe clearly labeled FAILED!)
            forced_idx = 0
            comp_clashes, mech_clashes = [], []
            per_item_records = []
            placed_shapes_3d = {}

            if include_u5_swap and bid == "PCB1":
                u5_orig = post_base["PCB1"]["U5"]
                sp_u5 = R1P_PKG_CATALOG["SOT563_TPS62A01"]
                loc_u5 = Part.makeBox(sp_u5["body"][0], sp_u5["body"][1], sp_u5["h_max"], Vector(-sp_u5["body"][0] / 2, -sp_u5["body"][1] / 2, 0.0))
                w_u5 = bld.map_pcb_local_to_world(loc_u5, "PCB1", u5_orig["x"], u5_orig["y"], 0.0, "F.Cu")
                add_feat("MOD_PCB1_U5_TPS62A01", w_u5.copy())
                chx, chy = r1l.rot_half(*sp_u5["crt"], 0.0)
                min_cg, nb_ref = 99.0, ""
                for oref, o in post_base["PCB1"].items():
                    if oref == "U5" or o["layer"] != "F.Cu":
                        continue
                    ochx, ochy = r1l.rot_half(*o["box"]["crt"], o["rot"])
                    cg = r1l.box_gap(u5_orig["x"], u5_orig["y"], chx, chy, o["x"], o["y"], ochx, ochy)
                    if cg < min_cg:
                        min_cg, nb_ref = cg, oref
                u5_md = sorted([(r1l.min_dist(w_u5, mech_objs[m]), r1l.common_vol(w_u5, mech_objs[m]), m) for m in mech_targets["PCB1"]])
                rec_u5 = {
                    "config": cfg_key, "option": opt_lbl, "route": rte_lbl, "board": "PCB1", "ref": "U5_SWAP_TPS62A01", "module": "M01-A2",
                    "mpn": sp_u5["mpn"], "package": sp_u5["pkg"], "pins": sp_u5["pins"], "btc_epad": False, "envelope_basis": sp_u5["envelope_basis"],
                    "guar_max_dims_mm": [sp_u5["body"][0], sp_u5["body"][1], sp_u5["h_max"]],
                    "crtyd_area_mm2": round(sp_u5["crt"][0] * sp_u5["crt"][1], 2),
                    "placement_status": "IN_PLACE_CONFLICT_NEEDS_NEIGHBOR_REPACK",
                    "upper_bound_status": "CONFLICTS_U4_AT_0DEG_PASSES_AT_90DEG_WITH_2x0201_REPACK",
                    "layer": "F.Cu", "xy_mm": [u5_orig["x"], u5_orig["y"]], "rot_deg": 0.0,
                    "dist_to_anchor_mm": 0.0,
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref,
                    "rework_status": "FAIL_NEIGHBOR_OVERLAP",
                    "nearest_3d_mech": u5_md[0][2], "nearest_3d_mech_dist_mm": round(u5_md[0][0], 3), "mech_clash_vol_mm3": round(u5_md[0][1], 5),
                    "comp_clash_count": 0, "comp_clash_vol_mm3": 0.0, "comp_clash_partners": [],
                    "note": sp_u5["pinout_note"],
                }
                per_item_records.append(rec_u5)
                all_csv_rows.append(rec_u5)

            for ref, mod_tag, pk, pref_lay, tgt in item_list:
                sp = R1P_PKG_CATALOG[pk]
                if ref in pl_real:
                    lay, x, y, rot = pl_real[ref]
                    p_stat = "PLACED_ZERO_CLASH"
                else:
                    lay = pref_lay
                    ox = ((forced_idx % 5) - 2) * 1.15
                    oy = ((forced_idx // 5) % 3 - 1) * 1.05
                    is_z2_only = (bid == "PCB1" and sp["h_max"] > 0.74)
                    x = round(min(max(tgt[0] + ox, 13.5 if is_z2_only else 2.0), 30.0 if is_z2_only else (bl - 2.0)), 2)
                    y = round(min(max(tgt[1] + oy, 1.6), bw - 1.6), 2)
                    rot = 0.0
                    forced_idx += 1
                    p_stat = "FAILED_UNPLACEABLE_FORCED_CLASH_PROBE"
                u_stat = "FITS_IF_ALL_0201_DELETED" if ref in pl_upper else "IMPOSSIBLE_EVEN_WITH_ALL_0201_DELETED"

                bx, by, hz = sp["body"][0], sp["body"][1], sp["h_max"]
                loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
                wshp = bld.map_pcb_local_to_world(loc, bid, x, y, rot, lay)
                tag_pref = "OK" if p_stat == "PLACED_ZERO_CLASH" else "FAIL"
                add_feat(re.sub(r"[^A-Za-z0-9_]", "_", f"{tag_pref}_{bid}_{ref}"), wshp.copy())
                shapes_this_opt[bid][ref] = (wshp, lay, x, y, rot, p_stat, sp)
                if p_stat == "PLACED_ZERO_CLASH":
                    placed_shapes_3d[ref] = (wshp, lay)

                # 2D min Courtyard & body gap vs ALL post_base + placed peers on same layer
                chx, chy = r1l.rot_half(*sp["crt"], rot)
                bhx, bhy = r1l.rot_half(*sp["body"], rot)
                min_cg, min_bg, nb_ref = 99.0, 99.0, ""
                check_pool = obs_real if p_stat == "PLACED_ZERO_CLASH" else post_base[bid]
                for oref, o in check_pool.items():
                    if oref == ref or o["layer"] != lay:
                        continue
                    ochx, ochy = r1l.rot_half(*o["box"]["crt"], o["rot"])
                    obhx, obhy = r1l.rot_half(*o["box"]["body"], o["rot"])
                    cg = r1l.box_gap(x, y, chx, chy, o["x"], o["y"], ochx, ochy)
                    bg = r1l.box_gap(x, y, bhx, bhy, o["x"], o["y"], obhx, obhy)
                    if cg < min_cg:
                        min_cg, nb_ref = cg, oref
                    if bg < min_bg:
                        min_bg = bg

                # Rework nozzle keepout check (BTC/EPAD needs >=1.50mm radial body gap; gullwing/chip >=0.35-0.60mm)
                if p_stat != "PLACED_ZERO_CLASH":
                    rwk_stat = "FAIL_UNPLACEABLE"
                elif sp["btc_epad"] and min_bg < sp["rework_keepout_radial_mm"]:
                    rwk_stat = f"WARN_BTC_REWORK_TIGHT (min_body_gap={min_bg:.2f}mm < {sp['rework_keepout_radial_mm']:.2f}mm nozzle keepout; needs preheat+AXI)"
                elif min_bg < sp["rework_keepout_radial_mm"]:
                    rwk_stat = f"WARN_TIGHT_REWORK (min_body_gap={min_bg:.2f}mm < {sp['rework_keepout_radial_mm']:.2f}mm)"
                else:
                    rwk_stat = f"PASS_REWORK_CLEAR (min_body_gap={min_bg:.2f}mm)"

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

                # 3D B-Rep check vs post_base solids on same layer
                c_hits, c_vol_sum = [], 0.0
                for oref, oshp in base_3d[bid].items():
                    if post_base[bid][oref]["layer"] != lay:
                        continue
                    vc = r1l.common_vol(wshp, oshp)
                    if vc > VOL_THRESH:
                        c_hits.append(f"{oref}({vc:.3f}mm3)")
                        c_vol_sum += vc
                        comp_clashes.append({"board": bid, "new_ref": ref, "existing_ref": oref, "layer": lay, "vol_mm3": round(vc, 5)})

                rec = {
                    "config": cfg_key, "option": opt_lbl, "route": rte_lbl, "board": bid, "ref": ref, "module": mod_tag,
                    "mpn": sp["mpn"], "package": sp["pkg"], "pins": sp["pins"], "btc_epad": sp["btc_epad"], "envelope_basis": sp["envelope_basis"],
                    "guar_max_dims_mm": [bx, by, hz], "crtyd_area_mm2": round(sp["crt"][0] * sp["crt"][1], 2),
                    "placement_status": p_stat, "upper_bound_status": u_stat,
                    "layer": lay, "xy_mm": [x, y], "rot_deg": rot,
                    "dist_to_anchor_mm": round(math.hypot(x - tgt[0], y - tgt[1]), 2),
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref,
                    "rework_status": rwk_stat,
                    "nearest_3d_mech": md_list[0][2], "nearest_3d_mech_dist_mm": round(md_list[0][0], 3), "mech_clash_vol_mm3": round(md_list[0][1], 5),
                    "comp_clash_count": len(c_hits), "comp_clash_vol_mm3": round(c_vol_sum, 4), "comp_clash_partners": c_hits,
                    "note": sp["pinout_note"],
                }
                per_item_records.append(rec)
                all_csv_rows.append(rec)

            # Verify zero 3D peer-to-peer clashes among PLACED items!
            placed_peer_clashes = 0
            p_keys = list(placed_shapes_3d.keys())
            for i in range(len(p_keys)):
                for j in range(i + 1, len(p_keys)):
                    s1, l1 = placed_shapes_3d[p_keys[i]]
                    s2, l2 = placed_shapes_3d[p_keys[j]]
                    if l1 == l2 and r1l.common_vol(s1, s2) > VOL_THRESH:
                        placed_peer_clashes += 1

            # Also check if any PLACED tall/IC items had to migrate far (>10mm) from their electrical anchor
            long_trace_migrations = [
                {"ref": r["ref"], "layer": r["layer"], "xy_mm": r["xy_mm"], "dist_to_anchor_mm": r["dist_to_anchor_mm"]}
                for r in per_item_records if r["placement_status"] == "PLACED_ZERO_CLASH" and r["dist_to_anchor_mm"] >= 10.0 and r["pins"] >= 3
            ]

            res_by_board[bid] = {
                "gross_added_fps": len(item_list),
                "removed_from_r1l_fps": len(rem_map[bid]),
                "net_delta_vs_r1l_fps": len(item_list) - len(rem_map[bid]),
                "post_r1o_board_total_fps": len(post_base[bid]) + len(item_list),
                "realistic_placed_zero_clash": len(pl_real),
                "realistic_failed": len(fl_real),
                "realistic_failed_refs": fl_real,
                "placed_zero_clash_refs": {k: {"layer": v[0], "xy_mm": [v[1], v[2]], "rot_deg": v[3]} for k, v in pl_real.items()},
                "placed_peer_3d_clashes": placed_peer_clashes,
                "long_trace_ic_migrations_ge10mm": long_trace_migrations,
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
            print(f"  {cfg_key:12s} {bid}: Net={net_p1 if bid=='PCB1' else net_p2:+d} | Realistic={len(pl_real)}/{len(item_list)} placed ({len(fl_real)} FAILED: {fl_real[:5]}{'...' if len(fl_real)>5 else ''}) | UpperBound(no0201)={len(pl_upper)}/{len(item_list)} ({len(fl_upper)} IMPOSSIBLE: {fl_upper}) | Forced3DClashes={len(comp_clashes)} ({res_by_board[bid]['forced_probe_3d_comp_clash_total_vol_mm3']:.3f}mm3)")

        # Export native FCStd & STEP + STEP reload check
        out_fcstd = OUT_DIR / f"HALO_R1P_{cfg_key}_Isolated.FCStd"
        out_step = OUT_DIR / f"HALO_R1P_{cfg_key}_Isolated.step"
        doc_out.recompute()
        doc_out.saveAs(str(out_fcstd))
        Part.export(export_objs, str(out_step))
        step_chk = Part.read(str(out_step))
        cad_meta = {
            "fcstd_path": f"engineering/me/ic01_r1p/{out_fcstd.name}",
            "fcstd_bytes": out_fcstd.stat().st_size,
            "fcstd_sha256": sha256_bytes(out_fcstd.read_bytes()),
            "step_path": f"engineering/me/ic01_r1p/{out_step.name}",
            "step_bytes": out_step.stat().st_size,
            "step_sha256": sha256_bytes(out_step.read_bytes()),
            "step_reload_solids": len(step_chk.Solids),
            "step_reload_volume_mm3": round(float(step_chk.Volume), 3),
        }
        print(f"  CAD_EXPORT {cfg_key:12s}: Objects={len(export_objs)} FCStd={cad_meta['fcstd_bytes']}B STEP={cad_meta['step_bytes']}B Solids={cad_meta['step_reload_solids']} Vol={cad_meta['step_reload_volume_mm3']}mm3")

        board_verdict = (
            "PASS_ISOLATED_GEOMETRY_ONLY"
            if (res_by_board["PCB1"]["realistic_failed"] == 0 and res_by_board["PCB2"]["realistic_failed"] == 0 and not include_u5_swap)
            else "FAIL_SPATIAL_INTEGRATION_ON_EXISTING_OUTLINES"
        )
        all_option_results[cfg_key] = {
            "option": opt_lbl, "route": rte_lbl,
            "net_delta_vs_r1l_total": exp_tot,
            "net_delta_vs_r1l_split": f"+{exp_p1} PCB1 / +{exp_p2} PCB2",
            "post_r1o_3board_isolated_total_fps": 351 + exp_tot,
            "spatial_verdict": board_verdict,
            "area_and_pigeonhole_proof": area_proof,
            "PCB1": res_by_board["PCB1"],
            "PCB2": res_by_board["PCB2"],
            "cad_export": cad_meta,
        }
        all_shapes_store[cfg_key] = shapes_this_opt

    # Write R1P_OPTION12_COMPONENT_COLLISION_AND_REWORK_MATRIX.csv
    with open(OUT_MATRIX_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "config", "option", "route", "board", "ref", "module", "mpn", "package", "pins", "btc_epad", "envelope_basis",
            "guar_max_x_mm", "guar_max_y_mm", "guar_max_h_mm", "crtyd_area_mm2",
            "placement_status", "upper_bound_status", "layer", "x_mm", "y_mm", "rot_deg", "dist_to_anchor_mm",
            "min_2d_crtyd_gap_mm", "nearest_2d_nb", "rework_status",
            "nearest_3d_mech", "nearest_3d_mech_dist_mm", "mech_clash_vol_mm3",
            "comp_clash_count", "comp_clash_vol_mm3", "comp_clash_partners", "notes",
        ])
        for rec in all_csv_rows:
            w.writerow([
                rec["config"], rec["option"], rec["route"], rec["board"], rec["ref"], rec["module"], rec["mpn"], rec["package"],
                rec["pins"], rec["btc_epad"], rec["envelope_basis"],
                rec["guar_max_dims_mm"][0], rec["guar_max_dims_mm"][1], rec["guar_max_dims_mm"][2], rec["crtyd_area_mm2"],
                rec["placement_status"], rec["upper_bound_status"], rec["layer"], rec["xy_mm"][0], rec["xy_mm"][1], rec["rot_deg"], rec["dist_to_anchor_mm"],
                rec["min_2d_crtyd_gap_mm"], rec["nearest_2d_nb"], rec["rework_status"],
                rec["nearest_3d_mech"], rec["nearest_3d_mech_dist_mm"], rec["mech_clash_vol_mm3"],
                rec["comp_clash_count"], rec["comp_clash_vol_mm3"], "; ".join(rec["comp_clash_partners"]), rec["note"],
            ])

    # =========================================================================
    # PM2 PART 3: WORST-CASE & RSS TOLERANCE CHAINS FOR NEW R1-O O04 PACKAGES
    # =========================================================================
    tol_chains = [
        r1l.eval_tol_chain(
            "R1P-TOL-01_FAIL_WSON_0P80_PCB1_FCU_APG",
            "FAIL: TLV9002IDSGR / TPS3808G12DRVR (0.80mm MAX) on PCB1 F.Cu under baseline APG_R (1.070mm nom)",
            1.070 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.055mm linear WC): 0.80mm MAX WSON STILL exceeds PCB1 F.Cu APG_R 0.74mm WC cap!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-02_PASS_WSON_0P80_PCB2_FCU_APG_L",
            "PASS: TLV9002IDSGR (0.80mm MAX) on PCB2 F.Cu under Thermal_APG_Spreader_L (1.220mm nom)",
            1.220 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "PASS (+0.095mm linear WC >= 0.050mm): TLV9002 0.80mm MAX validly unlocks PCB2 F.Cu under APG_L!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-03_FAIL_U40G12_0P80_PCB1_BCU_Z3_SPK",
            "FAIL: U40 TPS3808G12DRVR (0.80mm MAX) at old U40 Z3 slot (37.25,6.67) vs SPK_R (1.050mm nom)",
            1.050 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SPK_Cavity_Tol", 0.150, 0.150)],
            0.050, "FAIL (-0.060mm linear WC): U40 TPS3808G12 cannot stay at old TPS3897 (0.60mm) Z3 slot!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-04_FAIL_DFN8_0P90_PCB1_FCU_APG",
            "FAIL: MCP6567T-E/MF claimed 8-DFN (0.90mm MAX) on PCB1 F.Cu under APG_R (1.070mm nom)",
            1.070 - 0.900, 0.040 - 0.050,
            [("DFN_0p85_to_0p90", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.155mm linear WC): 0.90mm MAX DFN prohibited under PCB1 APG_R!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-05_FAIL_DFN8_0P90_PCB1_FCU_FRONT",
            "FAIL: MCP6567T-E/MF claimed 8-DFN (0.90mm MAX) on PCB1 F.Cu front outside APG_R (1.200mm nom)",
            1.200 - 0.900, 0.040 - 0.050,
            [("DFN_0p85_to_0p90", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "FAIL (+0.010mm < 0.050mm req; strictly -0.040mm below req): 0.90mm MAX exceeds front 0.86mm cap!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-06_FAIL_DFN8_0P90_PCB2_FCU_APG_L",
            "FAIL: MCP6567T-E/MF claimed 8-DFN (0.90mm MAX) on PCB2 F.Cu under APG_L (1.220mm nom)",
            1.220 - 0.900, 0.040 - 0.050,
            [("DFN_0p85_to_0p90", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.005mm linear WC): 0.90mm MAX DFN confined to PCB2 B.Cu!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-07_HARD_CLASH_BAS16DW_1P10_PCB1_FCU_APG",
            "HARD CLASH: BAS16DW (true SOT-363 1.10mm MAX, corrected from O04 0.95mm typ) on PCB1 F.Cu APG_R (1.070mm nom)",
            1.070 - 1.100, 0.040 - 0.150,
            [("SOT363_0p95_to_1p10", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "HARD 3D COLLISION (0.1584mm3, -0.355mm linear WC): Confined to PCB1 B.Cu Z2!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-08_FAIL_BAS16DW_1P10_PCB2_FCU_APG_L",
            "FAIL: BAS16DW (true SOT-363 1.10mm MAX) on PCB2 F.Cu under APG_L (1.220mm nom)",
            1.220 - 1.100, 0.040 - 0.150,
            [("SOT363_0p95_to_1p10", 0.150, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.205mm linear WC): Confined to PCB2 B.Cu!",
        ),
        r1l.eval_tol_chain(
            "R1P-TOL-09_PASS_WSON_0P80_PCB1_FCU_FRONT",
            "PASS (Z-ONLY, LONG-TRACE RISK): TLV9002 / U40_G12 (0.80mm MAX) on PCB1 F.Cu front outside APG (1.200mm nom)",
            1.200 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "PASS Z-clearance (+0.110mm WC), BUT forces 21-31mm trace crossing U1 (worsens R1L-ME-ROUTE-01!)",
        ),
    ]
    for tc in tol_chains:
        print(f"  TOL {tc['chain_id']:48s}: Nom={tc['nominal_geometric_gap_mm']:+.3f} WC={tc['wc_min_clearance_mm']:+.3f}({tc['wc_verdict']})")

    # =========================================================================
    # PM3 PART 1: SAME-VERSION R1-O THERMAL LEDGER (BOUND TO de4ac840 O01/O03)
    # =========================================================================
    o01_iq = o01_json["repro_tpd_ramps_and_temp"]["o01_c1_4branch_iq_audit"]
    ra_o03 = o03_json["cases"]["route_a_100mw_5us_520ms"]["independent_energy_windows"]["late_steady_530_550ms"]
    rb_o03 = o03_json["cases"]["route_b_80mw_5us_520ms"]["independent_energy_windows"]["late_steady_530_550ms"]

    ra_p_passives = round(ra_o03["E_loss_passives_esr_dcr_mJ"] / 20.0 * 1000.0, 3)  # mJ / 20ms = W -> *1000? Wait: mJ / ms = W! So mJ / 0.020s = mW!
    # CHECK UNITS CAREFULLY: 0.026863 mJ / 20 ms = 0.026863e-3 J / 0.020 s = 1.34315e-3 W = 1.343 mW! Exact formula: mJ / (dt_ms / 1000.0) = mJ * 50.0!
    ra_p_passives = round(ra_o03["E_loss_passives_esr_dcr_mJ"] * 50.0, 3)
    ra_p_conv = round(ra_o03["E_loss_converters_independent_mJ"] * 50.0, 3)
    ra_p_4br_o02 = round(ra_o03["E_loss_4branch_plus_o02_dissipation_mJ"] * 50.0, 3)
    ra_p_4br = round(ra_o03["E_4branch_port_mJ"] * 50.0, 3)
    ra_p_o02 = round(ra_o03["E_o02_port_mJ"] * 50.0, 3)
    ra_p_loss_tot = round(ra_o03["avg_P_in_mW"] - ra_o03["avg_P_load_mW"], 3)

    rb_p_passives = round(rb_o03["E_loss_passives_esr_dcr_mJ"] * 50.0, 3)
    rb_p_conv = round(rb_o03["E_loss_converters_independent_mJ"] * 50.0, 3)
    rb_p_4br_o02 = round(rb_o03["E_loss_4branch_plus_o02_dissipation_mJ"] * 50.0, 3)
    rb_p_4br = round(rb_o03["E_4branch_port_mJ"] * 50.0, 3)
    rb_p_o02 = round(rb_o03["E_o02_port_mJ"] * 50.0, 3)
    rb_p_loss_tot = round(rb_o03["avg_P_in_mW"] - rb_o03["avg_P_load_mW"], 3)

    thermal_audit = {
        "source_binding": "de4ac840:engineering/master_r5_r6_r3/ic01_r1o_closure/O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json & O03_INDEPENDENT_ENERGY_LEDGER.json",
        "r1n_gpt_hw_01_caveat_retained": "R1-O O03 5us closes to 0.0025uJ, BUT 2us Route A diagnostic residual (276.5763uJ / 0.458%) and collapsed-zone non-physical residuals remain OPEN (R1N-GPT-HW-01); model power inputs != physical thermal test.",
        "normal_4cell_3v80_quiescent_mW": {
            "r1l_k02b_k03d_ref_mW": 0.926,
            "r1n_n02c1_4branch_mW": 3.169,
            "r1o_o01c1_4branch_3v80_mW": o01_iq["p_4br_3v80_mW"],
            "r1o_o01c1_4branch_3v15_mW": o01_iq["p_4br_3v15_mW"],
            "delta_r1o_vs_r1n_mW": round(o01_iq["p_4br_3v80_mW"] - 3.169, 4),
            "delta_r1o_vs_r1l_mW": round(o01_iq["p_4br_3v80_mW"] - 0.926, 4),
            "per_board_split_mW": {"PCB1_RB_RR": round(o01_iq["p_4br_3v80_mW"] / 2.0, 4), "PCB2_LB_LR": round(o01_iq["p_4br_3v80_mW"] / 2.0, 4)},
            "u40_tps3808g12_iq_saving_3v80_mW": -0.0418,
            "hotspot_density_note": "Option 1 consolidates 2x servo + 2x comparator into two BTC EPAD packages (TLV9002 8-WSON & MCP6567 8-DFN) per board, concentrating ~3.61mW quiescent + switching into two smaller pads (minor absolute dT <0.5C, requires GND copper via fanout under EPAD).",
        },
        "single_cell_steady_state_530_550ms_5us_mW": {
            "Route_A_100mW_TPS62A01_buck": {
                "avg_P_in_mW": ra_o03["avg_P_in_mW"],
                "avg_P_load_mW": ra_o03["avg_P_load_mW"],
                "P_loss_total_mW": ra_p_loss_tot,
                "P_loss_converters_U4_U5_mW": ra_p_conv,
                "P_loss_passives_esr_dcr_mW": ra_p_passives,
                "P_loss_4branch_port_mW": ra_p_4br,
                "P_loss_o02_port_mW": ra_p_o02,
                "P_loss_4branch_plus_o02_mW": ra_p_4br_o02,
                "delta_total_loss_vs_r1n_mW": round(ra_p_loss_tot - 13.965, 3),
                "local_hotspot_note": "3.754mW combined U4+U5 buck converter loss (~0.6-0.9C local rise across SOT-563 + 2016 inductors under intact APG_R)",
            },
            "Route_B_80mW_LP5907_LDO": {
                "avg_P_in_mW": rb_o03["avg_P_in_mW"],
                "avg_P_load_mW": rb_o03["avg_P_load_mW"],
                "P_loss_total_mW": rb_p_loss_tot,
                "P_loss_converters_U4_U5_mW": rb_p_conv,
                "P_loss_passives_esr_dcr_mW": rb_p_passives,
                "P_loss_4branch_port_mW": rb_p_4br,
                "P_loss_o02_port_mW": rb_p_o02,
                "P_loss_4branch_plus_o02_mW": rb_p_4br_o02,
                "delta_total_loss_vs_r1n_mW": round(rb_p_loss_tot - 24.751, 3),
                "converter_loss_excess_vs_RouteA_mW": round(rb_p_conv - ra_p_conv, 3),
                "local_hotspot_note": "14.874mW converter loss (+11.120mW / 3.96x vs Route A!) concentrated in 1.0x1.0mm X2SON-4 LP5907 -> ~2.4-3.3C local die rise under intact APG_R",
            },
        },
        "thermal_path_and_boundary_conditions": {
            "U5_to_TH_SKIN_R_mm": round(math.hypot(18.60 - 15.05, 3.55 - 3.60), 3),
            "U5_to_U1_ESP32_mm": round(math.hypot(18.60 - 10.20, 3.55 - 3.90), 3),
            "APG_R_status": "INTACT / UNCUT (x=6.50..41.50mm, 0.10mm graphite k_xy~1500 W/mK); APG cutouts strictly forbidden.",
            "material_boundaries": "TR90 (k~0.20-0.24 W/mK, HDT ~110C) vs SLA (k~0.18-0.22 W/mK, HDT ~55-75C); internal convection, 6L copper spreading, BTC EPAD via array, and skin-liner thermal interface remain model-bounded (NO 3D transient FEM or physical chamber test).",
            "formal_gate_G26_status": "NOT_RUN / BLOCKED (model != physical <=41C wear test).",
        },
    }

    # =========================================================================
    # PM3 PART 2: INDEPENDENT WHOLE-GLASSES MASS LEDGER (ALL 4 OPTIONS, +8% ONCE!)
    # =========================================================================
    m01_a2_cat = round(0.0015 + 0.0151 + 3 * 0.0003 + 0.0017, 4)  # +0.0192g
    o01_dual_srv_cat = round(2 * 0.0080, 4)   # +0.0160g (2x TLV9002 8-WSON)
    o01_dual_srv_vend = round(2 * 0.0076, 4)  # +0.0152g
    o01_cmp_opt1_net = round(2 * 0.0140 - 4 * 0.0060, 4)  # +0.0040g (2x 8-DFN - 4x SC70-5; sensitivity MSOP8 = +0.0240g!)
    o01_cmp_opt1_msop8_net = round(2 * 0.0240 - 4 * 0.0060, 4)  # +0.0240g
    o01_dual_diode = round(2 * 0.0060, 4)     # +0.0120g (2x BAS16DW SOT-363)
    o01_passives_cat = round(16 * 0.0020 + 4 * 0.0003 - 2 * 0.0003, 4)   # +0.0326g (incl -2x0201 bypass cap credited by O04)
    o01_passives_vend = round(16 * 0.0007 + 4 * 0.0003 - 2 * 0.0003, 4)  # +0.0118g
    o02_u40_net_cat = round(0.0100 - 0.0030 - 3 * 0.0003, 4)    # +0.0061g (6-WSON 10mg vs 6-USON 3mg + 3x0201!)
    o02_u40_net_vend = round(0.0100 - 0.0025 - 3 * 0.0003, 4)   # +0.0066g
    n03_cat = round(0.0060 + 0.0060 + 0.0060 + 2 * 0.0020 + 4 * 0.0003, 4)   # +0.0232g
    n03_vend = round(0.0060 + 0.0060 + 0.0030 + 2 * 0.0007 + 4 * 0.0003, 4)  # +0.0176g

    mass_deltas_vs_r1l = {
        "Opt1_RouteA": {
            "cat_g": round(m01_a2_cat + o01_dual_srv_cat + o01_cmp_opt1_net + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
            "vend_g": round(m01_a2_cat + o01_dual_srv_vend + o01_cmp_opt1_net + o01_dual_diode + o01_passives_vend + o02_u40_net_vend + n03_vend, 4),
            "o04_rough_est_g": 0.0440,
            "msop8_sensitivity_cat_g": round(m01_a2_cat + o01_dual_srv_cat + o01_cmp_opt1_msop8_net + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
        },
        "Opt1_RouteB": {
            "cat_g": round(o01_dual_srv_cat + o01_cmp_opt1_net + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
            "vend_g": round(o01_dual_srv_vend + o01_cmp_opt1_net + o01_dual_diode + o01_passives_vend + o02_u40_net_vend + n03_vend, 4),
            "o04_rough_est_g": 0.0190,
            "msop8_sensitivity_cat_g": round(o01_dual_srv_cat + o01_cmp_opt1_msop8_net + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
        },
        "Opt2_RouteA": {
            "cat_g": round(m01_a2_cat + o01_dual_srv_cat + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
            "vend_g": round(m01_a2_cat + o01_dual_srv_vend + o01_dual_diode + o01_passives_vend + o02_u40_net_vend + n03_vend, 4),
            "o04_rough_est_g": 0.0460,
        },
        "Opt2_RouteB": {
            "cat_g": round(o01_dual_srv_cat + o01_dual_diode + o01_passives_cat + o02_u40_net_cat + n03_cat, 4),
            "vend_g": round(o01_dual_srv_vend + o01_dual_diode + o01_passives_vend + o02_u40_net_vend + n03_vend, 4),
            "o04_rough_est_g": 0.0210,
        },
    }
    print(f"MASS_DELTAS_VS_R1L | Opt1-A={mass_deltas_vs_r1l['Opt1_RouteA']['cat_g']:+.4f}g(vend {mass_deltas_vs_r1l['Opt1_RouteA']['vend_g']:+.4f}g) | Opt1-B={mass_deltas_vs_r1l['Opt1_RouteB']['cat_g']:+.4f}g | Opt2-A={mass_deltas_vs_r1l['Opt2_RouteA']['cat_g']:+.4f}g | Opt2-B={mass_deltas_vs_r1l['Opt2_RouteB']['cat_g']:+.4f}g")

    r1l_cum_no_apg = 0.0486
    r1g_anchors = [
        ("W1_TR90_EVT_MOLDED", "PACK-142_PREFERRED", 36.1230),
        ("W0_SLA_ZERO_TOOLING", "PACK-142_PREFERRED", 37.2406),
        ("W1_TR90_EVT_MOLDED", "PACK-149_FALLBACK", 36.6730),
        ("W0_SLA_ZERO_TOOLING", "PACK-149_FALLBACK", 37.7906),
    ]
    a1_replaced_g = 6.5614
    opt_fix_sep_g = 0.2500
    mass_key = {}

    with open(OUT_MASS_THERMAL_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "section", "scenario", "row_class", "material_track_mutually_exclusive", "pack_config",
            "r1g_anchor_net_g", "delta_vs_r1l_cat_g", "delta_vs_r1l_vend_g", "cum_delta_vs_r1g_cat_g",
            "r1p_net_mass_cat_g", "r1p_plus8pct_ONCE_cat_g", "r1p_plus8pct_ONCE_vend_g",
            "optical_tier", "optical_fixture_extra_g", "headroom_under_50g_cat_g",
            "gate_50g_model", "target_40g_model", "power_loss_steady_mW", "quiescent_4br_3v80_mW", "notes",
        ])
        # Thermal summary rows
        w.writerow(["THERMAL_R1O", "Route_A_100mW_TPS62A01", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", ra_p_loss_tot, o01_iq["p_4br_3v80_mW"], f"O03 5us avg_Pin={ra_o03['avg_P_in_mW']}mW; Conv={ra_p_conv}mW; 4br+O02={ra_p_4br_o02}mW; Passives={ra_p_passives}mW; APG_R intact; model != physical test"])
        w.writerow(["THERMAL_R1O", "Route_B_80mW_LP5907", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", rb_p_loss_tot, o01_iq["p_4br_3v80_mW"], f"O03 5us avg_Pin={rb_o03['avg_P_in_mW']}mW; Conv={rb_p_conv}mW (+{round(rb_p_conv-ra_p_conv,3)}mW/3.96x hotter at 1x1mm LP5907!); 4br+O02={rb_p_4br_o02}mW; APG_R intact; G26 NOT_RUN"])

        for s_key in ("Opt1_RouteA", "Opt1_RouteB", "Opt2_RouteA", "Opt2_RouteB"):
            d_cat = mass_deltas_vs_r1l[s_key]["cat_g"]
            d_vend = mass_deltas_vs_r1l[s_key]["vend_g"]
            cum_cat = round(r1l_cum_no_apg + d_cat, 4)
            cum_vend = round(r1l_cum_no_apg + d_vend, 4)
            p_loss = ra_p_loss_tot if "RouteA" in s_key else rb_p_loss_tot
            for cfg_id, pack, r1g_net in r1g_anchors:
                net_cat = r1g_net + cum_cat
                net_vend = r1g_net + cum_vend
                m8_cat = net_cat * 1.08
                m8_vend = net_vend * 1.08
                w.writerow([
                    "MASS_MODEL", s_key, "A0_NO_DISPLAY", cfg_id, pack,
                    round(r1g_net, 4), d_cat, d_vend, cum_cat,
                    round(net_cat, 4), round(m8_cat, 4), round(m8_vend, 4),
                    "N/A_A0", 0.0, round(50.0 - m8_cat, 4),
                    "PASS_MODEL" if m8_cat <= 50.0 else "FAIL_MODEL",
                    "PASS_LT40" if m8_cat < 40.0 else ("NET_LT40_ONLY" if net_cat < 40.0 else "GT40"),
                    p_loss, o01_iq["p_4br_3v80_mW"],
                    "TR90/SLA mutually exclusive; +8% ONCE; NO unapproved APG cut; CAD model != physical weighing (G13/G16 NOT_RUN); mass PASS does NOT override spatial FAIL",
                ])
                if pack == "PACK-142_PREFERRED":
                    mass_key[f"{s_key}_A0_{cfg_id}_PACK142"] = {"net_cat_g": round(net_cat, 4), "plus8_cat_g": round(m8_cat, 4), "plus8_vend_g": round(m8_vend, 4)}
                a1_core_cat = net_cat - a1_replaced_g
                a1_core_vend = net_vend - a1_replaced_g
                for opt_lbl, opt_g in (("AR_6g_preferred", 6.0), ("AR_7g_reference", 7.0), ("AR_8g_max", 8.0)):
                    for f_tag, f_add in (("FIX_INCL", 0.0), ("FIX_SEP_0P25G", opt_fix_sep_g)):
                        a1_net_cat = a1_core_cat + opt_g + f_add
                        a1_m8_cat = a1_net_cat * 1.08
                        a1_m8_vend = (a1_core_vend + opt_g + f_add) * 1.08
                        w.writerow([
                            "MASS_MODEL", s_key, f"{opt_lbl}_{f_tag}", cfg_id, pack,
                            round(r1g_net - a1_replaced_g + opt_g + f_add, 4), d_cat, d_vend, cum_cat,
                            round(a1_net_cat, 4), round(a1_m8_cat, 4), round(a1_m8_vend, 4),
                            opt_lbl, f_add, round(50.0 - a1_m8_cat, 4),
                            "PASS_MODEL" if a1_m8_cat <= 50.0 else "FAIL_MODEL",
                            "PASS_LT40" if a1_m8_cat < 40.0 else ("NET_LT40_ONLY" if a1_net_cat < 40.0 else "GT40"),
                            p_loss, o01_iq["p_4br_3v80_mW"],
                            f"A1_core={a1_core_cat:.4f}g + {opt_g:.1f}g opt + {f_add:.2f}g fix (+8% ONCE; G13/G16 NOT_RUN)",
                        ])
                        if pack == "PACK-142_PREFERRED" and f_tag == "FIX_INCL":
                            mass_key[f"{s_key}_{opt_lbl}_{cfg_id}_PACK142"] = {"net_cat_g": round(a1_net_cat, 4), "plus8_cat_g": round(a1_m8_cat, 4), "plus8_vend_g": round(a1_m8_vend, 4)}

    # =========================================================================
    # RENDER 4-PANEL VERIFICATION FIGURE (CAD_VIEW_R1P_OPT12_ROUTE_AB_FEASIBILITY.png)
    # =========================================================================
    def shape_to_mesh(name, shp, rgb, alpha=1.0, shiny=45.0, defl=0.15):
        verts_fc, tris_fc = shp.tessellate(defl)
        if not verts_fc or not tris_fc:
            return None
        return {"name": name, "V": np.array([[v.x, v.y, v.z] for v in verts_fc], dtype=np.float64),
                "F": np.array(tris_fc, dtype=np.int32), "rgb": np.array(rgb, dtype=np.float64),
                "alpha": float(alpha), "shiny": float(shiny), "draw_edge": True}

    # Build 3D render of Opt1_RouteA PCB1 B.Cu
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
    for ref, it in all_post_base_store["Opt1_RouteA"]["PCB1"].items():
        if ref.startswith(("TP_", "H_")) or it["box"].get("style") == "npth_hole":
            continue
        bx, by = it["box"]["body"]
        loc = Part.makeBox(bx, by, it["box"]["h_max"], Vector(-bx / 2, -by / 2, 0.0))
        shp = bld.map_pcb_local_to_world(loc, "PCB1", it["x"], it["y"], it["rot"], it["layer"])
        rgb = (0.10, 0.72, 0.95) if ref == "U39" else (0.42, 0.46, 0.52)
        m = shape_to_mesh(f"B_{ref}", shp, rgb, 0.95, defl=0.18)
        if m:
            meshes_p1.append(m)
    for ref, (wshp, lay, x, y, rot, p_stat, sp) in all_shapes_store["Opt1_RouteA"]["PCB1"].items():
        rgb = (0.12, 0.80, 0.35) if p_stat == "PLACED_ZERO_CLASH" else (0.96, 0.12, 0.12)
        m = shape_to_mesh(f"O1A_{ref}", wshp, rgb, 1.0, defl=0.15)
        if m:
            meshes_p1.append(m)

    img_bcu, w2p_bcu = rnd.render_ortho_zbuffer(
        meshes_p1, eye=(42.0, -38.0, 2.0), target=(69.3, -38.0, 0.0),
        width=1360, height=360, clip_box=(65.0, 72.5, -62.0, -15.5, -5.5, 5.5),
    )

    fig = plt.figure(figsize=(20.0, 14.0), dpi=160, facecolor="#F8FAFC")
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 1.08, 1.15], width_ratios=[1.0, 1.0], hspace=0.36, wspace=0.46)

    o1a = all_option_results["Opt1_RouteA"]
    o1b = all_option_results["Opt1_RouteB"]
    o2a = all_option_results["Opt2_RouteA"]
    o2b = all_option_results["Opt2_RouteB"]

    # Panel 1: 3D B-Rep PCB1 B.Cu view for Option 1 Route A
    ax1 = fig.add_subplot(gs[0, :])
    ax1.imshow(img_bcu)
    ax1.set_title(
        f"1. Native FreeCAD {fc_ver} 3D B-Rep — PCB1 B.Cu Option 1 Route A (+20 Net / 27 Gross, NOT FOR FAB)\n"
        f"Green = Placed Zero-Clash ({o1a['PCB1']['realistic_placed_zero_clash']}/27) | Red = Unplaceable Forced Clash Probe ({o1a['PCB1']['realistic_failed']}/27 FAIL) | Cyan = Retained U39",
        fontsize=10.0, fontweight="bold", color="#0F172A", pad=4,
    )
    ax1.axis("off")
    anchor_shp = all_shapes_store["Opt1_RouteA"]["PCB1"]["D_ISO_R"][0]
    bb_a = anchor_shp.BoundBox
    rnd.annotate_px(
        ax1, w2p_bcu, (bb_a.Center.x, bb_a.Center.y, bb_a.Center.z),
        f"Opt1 PCB1 Z2={o1a['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% (A) / {o1b['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% (B)\n"
        f"Opt2 PCB1 Z2={o2a['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% (A) / {o2b['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% (B)",
        dx_px=-125, dy_px=-72, color="#DC2626",
    )

    # Panel 2: All 4 Options vs R1-N Z2 Saturation & Realistic Placed/Failed Summary
    ax2 = fig.add_subplot(gs[1, 0])
    s_lbls = [
        "R1-N Route A (+27) [Retained]",
        "R1-N Route B (+23) [Retained]",
        "Opt2-A Z2 (if WSON in Z2)",
        "Opt1-A Z2 (real 8-MSOP!)",
        "Opt1-A Z2 (claimed 8-DFN)",
        "Opt2-B Z2 (if WSON in Z2)",
        "Opt1-B Z2 (claimed 8-DFN)",
        "Opt1-A PCB2 B.Cu (+tall)",
        "Opt2-A PCB2 B.Cu (+tall)",
    ]
    s_vals = [
        111.8, 108.0,
        o2a["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
        o1a["area_and_pigeonhole_proof"]["PCB1_Z2_if_real_MSOP8_MCP6567_pct"],
        o1a["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
        o2b["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
        o1b["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
        o1a["area_and_pigeonhole_proof"]["PCB2_B_Cu_with_strict_tall_pct"],
        o2a["area_and_pigeonhole_proof"]["PCB2_B_Cu_with_strict_tall_pct"],
    ]
    y_s = np.arange(len(s_lbls))
    s_cols = ["#991B1B" if v > 100 else ("#EA580C" if v > 85 else "#2563EB") for v in s_vals]
    ax2.barh(y_s, s_vals, color=s_cols, edgecolor="#1E293B", height=0.62)
    ax2.axvline(85.0, color="#D97706", linestyle="--", linewidth=1.2, label="85% Ref Ceiling (non-formal)")
    ax2.axvline(100.0, color="#991B1B", linestyle="-", linewidth=1.5, label="100% Area Overflow")
    for idx_v, val_v in enumerate(s_vals):
        ax2.text(val_v + 1.2, idx_v, f"{val_v:.1f}%", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0F172A")
    ax2.set_yticks(y_s)
    ax2.set_yticklabels(s_lbls, fontsize=8.0)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 134)
    ax2.set_xlabel("IPC Courtyard Occupancy (% of Usable Zone Area)", fontsize=8.6, fontweight="bold")
    ax2.set_title("2. R1-O Option 1/2 vs Retained R1-N Zone Occupancy", fontsize=9.6, fontweight="bold")
    ax2.grid(axis="x", linestyle=":", alpha=0.55)
    ax2.legend(loc="lower right", fontsize=7.6)

    # Panel 3: Linear WC Z-Clearance for New O04 Packages (WSON 0.80, DFN 0.90, BAS16DW 1.10)
    ax3 = fig.add_subplot(gs[1, 1])
    t_lbls = [
        "FAIL: BAS16DW 1.10 PCB1 APG",
        "FAIL: BAS16DW 1.10 PCB2 APG_L",
        "FAIL: DFN8 0.90 PCB1 APG",
        "FAIL: U40 0.80 Old Z3 SPK_R",
        "FAIL: WSON 0.80 PCB1 APG",
        "FAIL: DFN8 0.90 PCB2 APG_L",
        "FAIL: DFN8 0.90 PCB1 Front",
        "PASS: WSON 0.80 PCB2 APG_L",
        "PASS(Z): WSON 0.80 PCB1 Front",
    ]
    t_wc = [
        tol_chains[6]["wc_min_clearance_mm"], tol_chains[7]["wc_min_clearance_mm"],
        tol_chains[3]["wc_min_clearance_mm"], tol_chains[2]["wc_min_clearance_mm"],
        tol_chains[0]["wc_min_clearance_mm"], tol_chains[5]["wc_min_clearance_mm"],
        tol_chains[4]["wc_min_clearance_mm"], tol_chains[1]["wc_min_clearance_mm"],
        tol_chains[8]["wc_min_clearance_mm"],
    ]
    y_t = np.arange(len(t_lbls))
    t_cols = ["#DC2626" if v < 0.050 else ("#059669" if "PCB2" in l else "#D97706") for v, l in zip(t_wc, t_lbls)]
    ax3.barh(y_t, t_wc, color=t_cols, edgecolor="#1E293B", height=0.62)
    ax3.axvline(0.050, color="#059669", linestyle="--", linewidth=1.1, label="+0.050mm Min WC Req")
    ax3.axvline(0.0, color="#0F172A", linewidth=1.1)
    for idx_t, val_t in enumerate(t_wc):
        ha = "left" if val_t >= 0 else "right"
        off = 0.015 if val_t >= 0 else -0.015
        ax3.text(val_t + off, idx_t, f"{val_t:+.3f}mm", va="center", ha=ha, fontsize=7.8, fontweight="bold", color="#0F172A")
    ax3.set_yticks(y_t)
    ax3.set_yticklabels(t_lbls, fontsize=7.8)
    ax3.invert_yaxis()
    ax3.set_xlim(-0.56, 0.34)
    ax3.set_xlabel("Linear Worst-Case Z Clearance (mm)", fontsize=8.6, fontweight="bold")
    ax3.set_title("3. New O04 Package Z-Tolerance Proof (WSON/DFN/SOT-363/U40)", fontsize=9.5, fontweight="bold")
    ax3.grid(axis="x", linestyle=":", alpha=0.55)
    ax3.legend(loc="lower left", fontsize=7.6)

    # Panel 4: Side-by-Side 2D IPC Courtyard Maps (Opt1 Route A PCB1 B.Cu & Opt1 PCB2 B.Cu)
    ax4 = fig.add_subplot(gs[2, :])
    ax4.set_xlim(-0.8, 76.5)
    ax4.set_ylim(-0.8, 9.8)
    ax4.set_aspect("equal", adjustable="box")
    for x_off, bid, bl, bw, title_b in (
        (0.0, "PCB1", 42.0, 7.8, f"PCB1 B.Cu — Opt1-A: {o1a['PCB1']['realistic_placed_zero_clash']}/27 Placed, {o1a['PCB1']['realistic_failed']}/27 FAIL | Opt1-B: {o1b['PCB1']['realistic_placed_zero_clash']}/23 Placed"),
        (45.0, "PCB2", 30.0, 7.4, f"PCB2 B.Cu — Opt1: {o1a['PCB2']['realistic_placed_zero_clash']}/13 Placed, {o1a['PCB2']['realistic_failed']}/13 FAIL | Opt2: {o2a['PCB2']['realistic_placed_zero_clash']}/12 Placed"),
    ):
        ax4.add_patch(patches.Rectangle((x_off, 0.0), bl, bw, facecolor="#E8F5E9", edgecolor="#1B5E20", linewidth=1.5))
        ax4.text(x_off + 0.3, bw + 0.38, title_b, fontsize=8.5, fontweight="bold", color="#0F172A")
        if bid == "PCB1":
            ax4.add_patch(patches.Rectangle((x_off + 12.0, 0.0), 19.5, bw, facecolor="#FEF08A", edgecolor="#CA8A04", alpha=0.22, linestyle="--", linewidth=1.2))
            ax4.text(x_off + 12.3, bw - 0.55, f"Z2 (12..31.5mm): {o1a['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% Opt1-A", fontsize=7.0, fontweight="bold", color="#854D0E")
            ax4.add_patch(patches.Rectangle((x_off + 32.0, 2.3), 10.0, 3.2, facecolor="#FED7AA", edgecolor="#C2410C", alpha=0.32, linestyle="--", linewidth=0.9))
        for ref, it in all_post_base_store["Opt1_RouteA"][bid].items():
            if it["layer"] != "B.Cu":
                continue
            chx, chy = r1l.rot_half(*it["box"]["crt"], it["rot"])
            fc = "#94A3B8" if not it["is_0201"] else "#CBD5E1"
            ax4.add_patch(patches.Rectangle((x_off + it["x"] - chx, it["y"] - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor="#475569", alpha=0.78, linewidth=0.5))
        for ref, (_, lay, x, y, rot, p_stat, sp) in all_shapes_store["Opt1_RouteA"][bid].items():
            if lay != "B.Cu":
                continue
            chx, chy = r1l.rot_half(*sp["crt"], rot)
            fc, ec = ("#22C55E", "#14532D") if p_stat == "PLACED_ZERO_CLASH" else ("#EF4444", "#7F1D1D")
            ax4.add_patch(patches.Rectangle((x_off + x - chx, y - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor=ec, alpha=0.70, linewidth=1.2))
            if sp["h_max"] >= 0.80:
                ax4.text(x_off + x, y, ref.replace("_TLV333", ""), fontsize=5.6, ha="center", va="center", fontweight="bold", color="#FFFFFF")
    ax4.set_xlabel("Board Local X (mm) — Left: PCB1 (0..42mm) | Right: PCB2 (0..30mm, offset +45mm)", fontsize=8.6, fontweight="bold")
    ax4.set_ylabel("Board Local Y (mm)", fontsize=8.6, fontweight="bold")
    ax4.set_title("4. Exact B.Cu IPC Courtyard Packing Map (Opt1-A: Grey=Post-Removal R1-L Anchors | Green=Zero-Clash Placed | Red=Unplaceable Forced Probe)", fontsize=9.6, fontweight="bold")

    fig.suptitle("ZYD HALO IC01-R1-P-04 (04_ME) — Fixed R1-O O04 Option 1 & Option 2 Mechanical Spatial Feasibility Audit (NOT FOR FAB)", fontsize=11.8, fontweight="bold", y=0.985)
    fig.savefig(str(OUT_IMG), dpi=160, bbox_inches="tight", facecolor="#F8FAFC")
    plt.close(fig)

    # Determine honest overall verdict across all 4 options
    any_fully_placed = any(
        all_option_results[k]["spatial_verdict"] == "PASS_ISOLATED_GEOMETRY_ONLY"
        for k in all_option_results
    )
    overall_verdict = (
        "FAIL_ALL_FOUR_OPTIONS_ON_EXISTING_OUTLINES" if not any_fully_placed else "PARTIAL_OPTION_FEASIBLE_SEE_MATRIX"
    )

    # =========================================================================
    # WRITE MACHINE-READABLE CONSTRAINTS FOR FUTURE 00_MASTER (ME_R1P_MACHINE_CONSTRAINTS.json)
    # =========================================================================
    machine_constraints = {
        "schema_version": "ME_R1P_MACHINE_CONSTRAINTS_v1.0",
        "task_id": "IC01-R1-P-04",
        "window": "ZYD-HALO-04-ME",
        "governance": "NOT FROZEN / NOT FOR FAB / READ-ONLY MECHANICAL CONSTRAINTS FOR FUTURE 00_MASTER",
        "fixed_board_outlines_mm": {"PCB1": [42.0, 7.8, 0.8], "PCB2": [30.0, 7.4, 0.8], "PCB3": [17.0, 7.4, 0.8]},
        "prohibited_actions": ["board_expansion", "apg_cutout_without_owner_approval", "formal_338fp_pcb_edit", "008004_passives"],
        "zone_height_wc_limits_mm": {
            "PCB1_F_Cu_under_APG_R_x_gt_6p5": {"nominal_gap_mm": 1.070, "max_part_h_wc_pass_mm": 0.74, "status": "RESEARCH_REFERENCE_NOT_FORMAL_IPC_GATE"},
            "PCB1_F_Cu_front_x_le_6p5": {"nominal_gap_mm": 1.200, "max_part_h_wc_pass_mm": 0.86, "routing_penalty": "21-31mm trace crossing U1 (R1L-ME-ROUTE-01)"},
            "PCB1_B_Cu_Z1_x_lt_12p0": {"nominal_gap_mm": 0.900, "max_part_h_wc_pass_mm": 0.60, "interference_part": "HINGE_FPC_DYN_R"},
            "PCB1_B_Cu_Z2_12p0_to_31p5": {"nominal_gap_mm": 2.810, "max_part_h_wc_pass_mm": 1.25, "usable_area_mm2": round(z2_usable, 2), "r1l_occupied_mm2": 112.41, "opt1_post_removal_mm2": round(o1a["area_and_pigeonhole_proof"]["PCB1_B_Cu_Z2_post_removal_base_mm2"], 2)},
            "PCB1_B_Cu_Z3_TAIL_FPC_y_2p3_5p5": {"nominal_gap_mm": 0.720, "max_part_h_wc_pass_mm": 0.42, "interference_part": "TAIL_FPC_10P_R"},
            "PCB1_B_Cu_Z3_outside_FPC": {"nominal_gap_mm": 1.050, "max_part_h_wc_pass_mm": 0.75, "interference_part": "SPK_R_0712_SLIM_INTERIM", "impact": "BLOCKS 0.80mm MAX U40 TPS3808G12DRVR at old Z3 slot!"},
            "PCB2_F_Cu_under_APG_L": {"nominal_gap_mm": 1.220, "max_part_h_wc_pass_mm": 0.85, "impact": "ALLOWS 0.80mm MAX TLV9002IDSGR (+0.095mm WC), BLOCKS 0.90mm DFN & 1.10mm BAS16DW!"},
            "PCB2_B_Cu": {"nominal_gap_mm": 2.660, "max_part_h_wc_pass_mm": 1.25, "usable_area_mm2": round(pcb2_usable, 2)},
        },
        "option_feasibility_summary": {
            k: {
                "net_delta_vs_r1l": v["net_delta_vs_r1l_split"],
                "spatial_verdict": v["spatial_verdict"],
                "PCB1_placed_vs_gross": f"{v['PCB1']['realistic_placed_zero_clash']}/{v['PCB1']['gross_added_fps']}",
                "PCB1_failed_count": v["PCB1"]["realistic_failed"],
                "PCB1_upper_bound_impossible_count": v["PCB1"]["upper_bound_all0201_stripped_failed"],
                "PCB2_placed_vs_gross": f"{v['PCB2']['realistic_placed_zero_clash']}/{v['PCB2']['gross_added_fps']}",
                "PCB2_failed_count": v["PCB2"]["realistic_failed"],
                "PCB2_upper_bound_impossible_count": v["PCB2"]["upper_bound_all0201_stripped_failed"],
                "PCB1_Z2_pct_if_all_gt0p74_in_Z2": v["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
            }
            for k, v in all_option_results.items()
        },
        "actionable_redesign_blockers_for_future_00_master": [
            "R1P-ME-PKG-01: MCP6567T-E/MF is NOT a valid DS20002143 orderable 2x3mm DFN SKU (real MCP6567 is 8-MSOP 19.60mm2 x 1.10mm or 8-SOIC -> completely unusable on PCB1/PCB2). Verify real <=0.74mm dual/single OD comparator MPN with 05_SCM!",
            "R1P-ME-PKG-02: BAS16DW SOT-363 true max height is 1.10mm MAX (not 0.95mm typ) -> replace with SOD-923 (0.40mm MAX, 1.11mm2) or DFN1006/DFN1010 dual diode (<=0.50mm MAX) so diodes can sit on PCB1/PCB2 F.Cu!",
            "R1P-ME-PKG-03: U40 TPS3808G12DRVR (0.80mm MAX 6-WSON) fails old Z3 SPK_R WC (<=0.75mm) AND PCB1 APG_R (<=0.74mm); either use <=0.60-0.74mm package OR resolve PCB1 Z2 overcrowding.",
            "R1O-ME-PKG-01 RETAINED: U41_TLV333 (1.10mm SC70-5), D_VDD_OR (BAT54CW 1.10mm SOT-323 -> downgrade to existing BAT54CT 0.85mm or DFN <=0.60mm), and Q_U41 (unlocked MPN -> lock <=0.60mm DFN/SOT-563) must all drop below 0.74mm MAX to vacate saturated PCB1 B.Cu Z2!",
            "R1P-ME-DUAL-01: Dual-channel single-VDD ICs (TLV9002/MCP6567) couple independent RB+RR & LB+LR battery branches into one shared supply rail and span 3.75-3.90mm Kelvin sense traces; requires 00/01 common-cause & routing review.",
            "R1P-ME-RWK-01: Adding BTC EPAD packages (WSON/DFN) at tight body gaps (<1.50mm) requires hot-air preheat + AXI inspection; cannot assume standard manual rework.",
        ],
    }
    OUT_CONSTRAINTS_JSON.write_text(json.dumps(machine_constraints, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # =========================================================================
    # WRITE COMPLETE VERIFICATION JSON (ME_R1P_PM1_PM2_PM3_VERIFICATION.json)
    # =========================================================================
    report = {
        "schema_version": "ME_R1P_PM1_PM2_PM3_VERIFICATION_v1.0",
        "task_id": "IC01-R1-P-04",
        "window": "ZYD-HALO-04-ME",
        "freecad_version": fc_ver,
        "occ_version": occ_ver,
        "governance_status": "NOT FROZEN / NOT FOR FAB / ISOLATED_FEASIBILITY_AUDIT_ONLY / formal_routing_authorized=false",
        "overall_spatial_feasibility_verdict": overall_verdict,
        "pm1_package_envelope_and_baseline_reconciliation": {
            "strict_baseline_separation": {
                "formal_pcb_1db37ef3_counts": {**formal_counts, "total": 338, "status": "FORMAL_FROZEN_COPPER_ANCHOR_UNMODIFIED"},
                "formal_pcb_1db37ef3_sha256": formal_hashes,
                "historical_h00b_isolated_counts": {"PCB1": 190, "PCB2": 139, "PCB3": 16, "total": 345, "status": "ISOLATED_STUDY_NOT_FORMAL_PCB"},
                "historical_r1l_isolated_counts": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351, "status": "ISOLATED_OCCUPANCY_STUDY_BASE_FOR_R1O"},
                "retained_r1n_failed_counts": {
                    "Route_A": {"PCB1": 223, "PCB2": 153, "PCB3": 16, "total": 392, "delta_vs_r1l": "+41 (+27/+14)", "z2_pct": 111.8, "status": "RETAINED_HISTORICAL_FAIL_NOT_AUTO_APPLIED_TO_R1O"},
                    "Route_B": {"PCB1": 219, "PCB2": 153, "PCB3": 16, "total": 388, "delta_vs_r1l": "+37 (+23/+14)", "z2_pct": 108.0, "status": "RETAINED_HISTORICAL_FAIL_NOT_AUTO_APPLIED_TO_R1O"},
                },
                "r1o_o04_evaluated_counts_vs_r1l": {
                    "Option_1_Route_A": {"PCB1": 216, "PCB2": 149, "PCB3": 16, "total": 381, "delta_vs_r1l": "+30 (+20/+10)", "delta_vs_formal_338": "+43 (+33/+10)"},
                    "Option_1_Route_B": {"PCB1": 212, "PCB2": 149, "PCB3": 16, "total": 377, "delta_vs_r1l": "+26 (+16/+10)", "delta_vs_formal_338": "+39 (+29/+10)"},
                    "Option_2_Route_A": {"PCB1": 217, "PCB2": 150, "PCB3": 16, "total": 383, "delta_vs_r1l": "+32 (+21/+11)", "delta_vs_formal_338": "+45 (+34/+11)"},
                    "Option_2_Route_B": {"PCB1": 213, "PCB2": 150, "PCB3": 16, "total": 379, "delta_vs_r1l": "+28 (+17/+11)", "delta_vs_formal_338": "+41 (+30/+11)"},
                },
            },
            "verified_package_and_envelope_catalog": R1P_PKG_CATALOG,
            "pm1_audit_findings": [
                {"id": "R1P-ME-PKG-01", "severity": "P1_BLOCKER", "summary": "MCP6567T-E/MF (8-DFN 2x3x0.90mm) claimed by O04 is NOT an orderable SKU in Microchip DS20002143 (real MCP6567 is 8-MSOP 3.10x5.10x1.10mm or 8-SOIC); Option 1 evaluated at O04 claimed 8-DFN + MSOP-8 sensitivity."},
                {"id": "R1P-ME-PKG-02", "severity": "P1_CORRECTION", "summary": "BAS16DW SOT-363 true max seated height is 1.10mm MAX (A2_max=1.00 + A1_max=0.10mm), NOT 0.95mm typ quoted in O04; hard-clashes PCB1 APG_R and fails PCB2 APG_L WC."},
                {"id": "R1P-ME-PKG-03", "severity": "P1_BLOCKER", "summary": "U40 TPS3808G12DRVR (6-WSON 2.0x2.0x0.80mm MAX, 10mg) fails old U40 Z3 SPK_R WC (-0.060mm) and PCB1 APG_R WC (-0.055mm); O04 also cited deleted R_u40_1/2 as 0402 whereas actual R1-L uses 0201."},
                {"id": "R1P-ME-CNT-01", "severity": "P2_AUDIT", "summary": "O04-CHG-01 credits -2x 0201 bypass caps (-1 PCB1, -1 PCB2) that were NEVER in R1-N's +41 delta; requires deleting existing R1-L C_BP_RR & C_BP_LR (only valid if RB/RR & LB/LR share one VDD rail). If kept, true net counts are +2 higher (+32/+28 Opt1, +34/+30 Opt2)."},
                {"id": "R1P-ME-DUAL-01", "severity": "P1_COUPLING", "summary": "Merging RB+RR (3.90mm span) and LB+LR (3.75mm span) into single-VDD dual ICs (TLV9002 / MCP6567) creates common-cause single-rail coupling and cross-branch millivolt Kelvin routing constraints."},
                {"id": "R1P-ME-RWK-01", "severity": "P1_REWORK", "summary": "Adding leadless BTC EPAD packages (TLV9002 8-WSON, TPS3808G12 6-WSON, MCP6567 8-DFN) into dense pockets violates 1.50mm radial hot-air rework nozzle keepout and requires preheat + AXI."},
                {"id": "R1O-ME-PKG-01_RETAINED", "severity": "P2_INHERITED", "summary": "N03 BAT54CW (SOT-323 1.10mm vs formal BAT54CT SOT-523 0.85mm) and unlocked Q_U41 MPN (ENVELOPE_ASSUMPTION SOT-363 1.10mm) remain unresolved in O04."},
            ],
        },
        "pm2_native_freecad_spatial_feasibility": {
            "fixed_board_outlines_preserved": {"PCB1_mm": [42.0, 7.8, 0.8], "PCB2_mm": [30.0, 7.4, 0.8], "PCB3_mm": [17.0, 7.4, 0.8], "board_expansion_performed": False, "apg_cutout_approved": False},
            "height_zone_brep_probes": zone_probes,
            "options": all_option_results,
            "tolerance_chains": tol_chains,
            "artifacts": {
                "machine_constraints_json": f"engineering/me/ic01_r1p/{OUT_CONSTRAINTS_JSON.name}",
                "matrix_csv": f"engineering/me/ic01_r1p/{OUT_MATRIX_CSV.name}",
                "render_png": f"engineering/me/ic01_r1p/{OUT_IMG.name}",
            },
        },
        "pm3_thermal_and_mass_ledger": {
            "thermal_analysis": thermal_audit,
            "mass_reconciliation": {
                "deltas_vs_r1l_g": mass_deltas_vs_r1l,
                "key_configs_pack142_no_apg_cut": mass_key,
                "mass_and_thermal_csv": f"engineering/me/ic01_r1p/{OUT_MASS_THERMAL_CSV.name}",
                "honest_boundary": "All 4 options pass <=50g CAD model gate (+8% ONCE, TR90/SLA mutually exclusive, no APG cut), BUT model != physical scale weighing (G13/G16 NOT_RUN) AND thermal/mass PASS does NOT override spatial FAIL!",
            },
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ALL_R1P_ARTIFACTS_GENERATED_OK | OVERALL_VERDICT={overall_verdict}")


if __name__ == "__main__":
    main()
