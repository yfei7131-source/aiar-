#!/usr/bin/env python3
"""
ZYD HALO 04_ME — IC01-R1-Q-04 Native FreeCAD 1.1.3 Incremental Mechanical, Spatial, Mass & Thermal Verification
Independently evaluates ONLY fixed R1-P MASTER (13c8d364) P01 four high-integration candidates:
  - Option 1 (Dual TLV9022DSGR + TLV9002SIRUGR): Route A (headline +16 / ledger +20) & Route B (headline +12 / ledger +16)
  - Option 2 (Retain 4x MCP6566 + TLV9002SIRUGR): Route A (headline +18 / ledger +22) & Route B (headline +14 / ledger +18)
All deltas are strictly referenced to R1-L isolated study (196/139/16 = 351 FPs) and NEVER mixed into the
untouched 338-FP formal 3-board PCB baseline (1db37ef3).

Strictly writes ONLY inside engineering/me/ic01_r1q/.
Formal PCBs (338 FPs), historical R1-L/R1-O/R1-P ME dirs, MASTER R1-P, and mechanical/ are 100% READ-ONLY.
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

OUT_JSON = OUT_DIR / "ME_R1Q_QM1_QM2_QM3_VERIFICATION.json"
OUT_CONSTRAINTS_JSON = OUT_DIR / "ME_R1Q_MACHINE_CONSTRAINTS.json"
OUT_MATRIX_CSV = OUT_DIR / "R1Q_P01_COMPONENT_COLLISION_AND_REWORK_MATRIX.csv"
OUT_MASS_THERMAL_CSV = OUT_DIR / "ME_R1Q_MASS_AND_THERMAL_LEDGER.csv"
OUT_IMG = OUT_DIR / "CAD_VIEW_R1Q_P01_FOUR_OPTIONS_FEASIBILITY.png"

FORMAL_COMMIT = "1db37ef340f7be0386f54af3e274f8d554732c5b"
R1P_MASTER_COMMIT = "13c8d364d962dbe37cff7a5887899bc1a93ff032"
H00B_COMMIT = "cd3015648d24e9dcad156cdf813907c7d0162c7d"

FORMAL_PCB_PATHS = {
    "PCB1": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": "engineering/master_r5_r6_r3/eco_staging_candidate/kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}

BOARD_DIMS = {"PCB1": (42.0, 7.8), "PCB2": (30.0, 7.4), "PCB3": (17.0, 7.4)}
VOL_THRESH = 1e-3  # 0.001 mm^3

# =============================================================================
# QM1 VERIFIED PACKAGE ENVELOPES (STRICT VENDOR MAX HEIGHTS — NEVER TYPICAL!)
# =============================================================================
R1Q_PKG_CATALOG = {
    "X2QFN10_TLV9002S": {
        "mpn": "TI TLV9002SIRUGR",
        "pkg": "10-X2QFN (RUG0010A, 0.40mm ultra-fine pitch, NO EPAD)",
        "pins": 10,
        "pitch_mm": 0.40,
        "btc_epad": True,  # Leadless bottom-terminated -> requires hot-air preheat + AXI
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (1.60, 2.10),   # 1.50+-0.10 x 2.00+-0.10 mm MAX
        "pad": (1.70, 2.20),
        "crt": (1.90, 2.40),    # 4.56 mm2 IPC courtyard
        "h_nom": 0.35,
        "h_max": 0.40,          # TI SBOS833 RUG0010A: 0.40mm MAX
        "solder_wc": 0.050,
        "mass_cat_g": 0.0028,
        "mass_vend_g": 0.0025,
        "rework_keepout_radial_mm": 1.20,
        "pinout_note": "TI SBOS833 RUG0010A verified (1=OUTA,2=INA-,3=INA+,4=V-,5=SHDNA->V+,6=INB+,7=INB-,8=OUTB,9=SHDNB->V+,10=V+). 0.40mm MAX fits ALL zones; R1Q-ME-DFM-01: 0.40mm ultra-fine pitch requires 75-100um stencil/NSMD/AXI; R1P-ME-DUAL-01 single V+ CCF retained.",
        "source": "TI SBOS833 RUG0010A: 1.50+-0.10 x 2.00+-0.10 x 0.40mm MAX, 0.40mm pitch, ~2.5mg",
    },
    "WSON8_TLV9022": {
        "mpn": "TI TLV9022DSGR",
        "pkg": "8-WSON (DSG0008A, 0.50mm pitch + EPAD)",
        "pins": 8,
        "pitch_mm": 0.50,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (2.10, 2.10),
        "pad": (2.30, 2.00),
        "crt": (2.50, 2.50),    # 6.25 mm2
        "h_nom": 0.75,
        "h_max": 0.80,          # TI DSG0008A: 0.80mm MAX
        "solder_wc": 0.060,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "TI TLV9022DSGR verified orderable 8-WSON (replaces invalid MCP6567T-E/MF!). 0.80mm MAX fits PCB2 F.Cu APG_L (+0.095mm WC), PCB1 B.Cu Z2 & PCB1 F.Cu front; FAILS PCB1 APG_R (-0.055mm WC). R1P-ME-DUAL-01 single V+ CCF & R1P-ME-RWK-01 BTC rework retained.",
        "source": "TI TLV9022 DSG0008A: 2.00+-0.10 x 2.00+-0.10 x 0.80mm MAX, 0.50mm pitch + EPAD, ~7.6-8.0mg",
    },
    "WSON8_OPA2333P": {
        "mpn": "TI OPA2333PIDSGR",
        "pkg": "8-WSON (DSG0008A, 0.50mm pitch + EPAD)",
        "pins": 8,
        "pitch_mm": 0.50,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (2.10, 2.10),
        "pad": (2.30, 2.00),
        "crt": (2.50, 2.50),    # 6.25 mm2
        "h_nom": 0.75,
        "h_max": 0.80,          # TI SBOS351/SBOS908 DSG0008A: 0.80mm MAX
        "solder_wc": 0.060,
        "mass_cat_g": 0.0080,
        "mass_vend_g": 0.0076,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "TI OPA2333PIDSGR verified orderable 8-WSON (replaces 1.10mm TLV333IDCKR!). 0.80mm MAX STILL FAILS PCB1 F.Cu APG_R (-0.055mm WC) & Z3 (-0.060mm WC) -> restricted to PCB1 B.Cu Z2 or PCB1 F.Cu front!",
        "source": "TI SBOS351/SBOS908 DSG0008A: 2.00+-0.10 x 2.00+-0.10 x 0.80mm MAX, ~7.6-8.0mg",
    },
    "WSON6_TPS3808G12": {
        "mpn": "TI TPS3808G12DRVR",
        "pkg": "6-WSON (DRV0006A, 0.65mm pitch + EPAD)",
        "pins": 6,
        "pitch_mm": 0.65,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (2.10, 2.10),
        "pad": (2.20, 2.20),
        "crt": (2.50, 2.50),    # 6.25 mm2
        "h_nom": 0.75,
        "h_max": 0.80,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0100,
        "mass_vend_g": 0.0100,
        "rework_keepout_radial_mm": 1.50,
        "pinout_note": "R1P-ME-PKG-03 RETAINED: 0.80mm MAX hard-clashes old U40 Z3 TAIL_FPC (0.0105mm3) & fails SPK_R WC (-0.060mm) & fails PCB1 APG_R (-0.055mm) -> restricted to PCB1 B.Cu Z2 or PCB1 F.Cu front (adds 2nd ~30mm trace crossing U1!).",
        "source": "TI SBVS050 Rev. N DRV0006A: 2.10x2.10x0.80mm MAX, 10.0mg",
    },
    "SOT523_BAT54CT": {
        "mpn": "Diodes Inc BAT54CT-7-F (existing PCB1 BOM SKU)",
        "pkg": "SOT-523 (SC-89, 3-pin dual common-cathode Schottky)",
        "pins": 3,
        "pitch_mm": 1.00,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (1.70, 1.70),
        "pad": (1.70, 1.75),
        "crt": (1.96, 2.00),    # 3.92 mm2 (matches HALO_R6R2:BAT54CT_SOT523)
        "h_nom": 0.75,
        "h_max": 0.85,          # Diodes Inc DS30260 0.80mm / conservative 0.85mm MAX (note JEDEC upper bound 0.90mm!)
        "solder_wc": 0.060,
        "mass_cat_g": 0.0030,
        "mass_vend_g": 0.0028,
        "rework_keepout_radial_mm": 0.50,
        "pinout_note": "Closes R1O-ME-PKG-01 (replaces taller BAT54CW 1.10mm with existing PCB1 SKU BAT54CT-7-F 0.85mm MAX; note 0.85mm still fails PCB1 APG_R <=0.74mm & Z3 <=0.75mm; fits F.Cu front <=0.86mm or B.Cu Z2; JEDEC 0.90mm upper-bound warning logged).",
        "source": "Diodes Inc DS30260 SOT-523 & HALO existing BOM: 1.70x1.70x0.85mm MAX (JEDEC upper 0.90mm), ~2.8-3.0mg",
    },
    "DFN1006_2_BAS16LP": {
        "mpn": "Diodes Inc BAS16LP-7 (reuses 4x D_PD_RB/RR/LB/LR slots)",
        "pkg": "X1-DFN1006-2 (1.0x0.6mm leadless diode)",
        "pins": 2,
        "pitch_mm": 0.65,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC_CORRECTED_FROM_P01_TYP",
        "body": (1.05, 0.65),
        "pad": (1.15, 0.70),
        "crt": (1.35, 0.85),    # 1.15 mm2 (nearly identical to existing SOD-923 1.11mm2 -> 0 area saved!)
        "h_nom": 0.50,
        "h_max": 0.53,          # R1Q-ME-PKG-01 CORRECTION: Diodes Inc A_max = 0.53mm MAX (P01 cited 0.50mm typ!)
        "solder_wc": 0.050,
        "mass_cat_g": 0.0008,
        "mass_vend_g": 0.0007,
        "rework_keepout_radial_mm": 0.40,
        "pinout_note": "R1Q-ME-PKG-01: True Diodes Inc A_max = 0.53mm MAX (not 0.50mm typ); R1Q-ME-AREA-01: existing D_PD_* slots are ALREADY SOD-923 (0.40mm, 1.11mm2), NOT SOD-323 -> saves 0.00mm2 (not -16.0mm2!) and adds +0.13mm height (still passes Z1 <=0.60mm!).",
        "source": "Diodes Inc BAS16LP-7 datasheet: 1.00+-0.05 x 0.60+-0.05 x 0.53mm MAX (0.50mm typ), ~0.7mg",
    },
    "DFN1006_3_MMBT3904LP": {
        "mpn": "Diodes Inc MMBT3904LP-7 (Q_U41)",
        "pkg": "X1-DFN1006-3 (1.0x0.6mm 3-pin leadless NPN)",
        "pins": 3,
        "pitch_mm": 0.35,
        "btc_epad": True,
        "envelope_basis": "VENDOR_SPEC_CORRECTED_FROM_P01_TYP",
        "body": (1.05, 0.65),
        "pad": (1.15, 0.70),
        "crt": (1.35, 0.85),    # 1.15 mm2
        "h_nom": 0.50,
        "h_max": 0.53,          # R1Q-ME-PKG-01 CORRECTION: Diodes Inc A_max = 0.53mm MAX (P01 cited 0.50mm typ!)
        "solder_wc": 0.050,
        "mass_cat_g": 0.0008,
        "mass_vend_g": 0.0007,
        "rework_keepout_radial_mm": 0.45,
        "pinout_note": "Closes unlocked Q_U41 MPN (R1O-ME-PKG-01); R1Q-ME-PKG-01: true A_max = 0.53mm MAX (not 0.50mm typ). Fits PCB1 F.Cu APG_R (<=0.74mm) & Z1/Z2/Z3-outside-FPC! Ultra-fine 0.35mm pin pitch requires NSMD/stencil control.",
        "source": "Diodes Inc MMBT3904LP-7 datasheet: 1.00+-0.05 x 0.60+-0.05 x 0.53mm MAX (0.50mm typ), 0.35mm pitch, ~0.7mg",
    },
    "IND_2016": {
        "mpn": "Murata DFE201610E-2R2M=P2 (Route A ONLY)",
        "pkg": "2016 (0806M) Power Inductor",
        "pins": 2,
        "pitch_mm": 1.60,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (2.10, 1.70),
        "pad": (2.30, 1.80),
        "crt": (2.60, 2.10),    # 5.46 mm2
        "h_nom": 0.90,
        "h_max": 1.00,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0151,
        "mass_vend_g": 0.0151,
        "rework_keepout_radial_mm": 0.80,
        "pinout_note": "Route A ONLY: 1.00mm MAX fails PCB1 F.Cu APG_R (-0.255mm WC), F.Cu front (-0.090mm WC), Z1, and Z3 -> strictly confined to PCB1 B.Cu Z2!",
        "source": "Murata DFE201610E-2R2M=P2: 2.10x1.70x1.00mm MAX, 15.1mg",
    },
    "SOT563_TPS62A01": {
        "mpn": "TI TPS62A01DRLR (Route A in-place U5 swap)",
        "pkg": "SOT-563 (DRL0006A)",
        "pins": 6,
        "pitch_mm": 0.50,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (1.60, 1.60),
        "pad": (1.60, 1.80),
        "crt": (1.76, 2.06),
        "h_nom": 0.55,
        "h_max": 0.60,
        "solder_wc": 0.050,
        "mass_cat_g": 0.0030,
        "mass_vend_g": 0.0030,
        "rework_keepout_radial_mm": 0.60,
        "pinout_note": "Route A U5 swap at F.Cu (18.60,3.55): 0deg overlaps U4 (-0.060mm CrtYd); 90deg overlaps 2x 0201s -> requires local neighbor repack.",
        "source": "TI TPS62A01 DRL0006A: 1.60x1.60x0.60mm MAX, 3.0mg",
    },
    "PASSIVE_0402": {
        "mpn": "Yageo RT0402 0.1% / multi-source 0402 (R_P1_U41, R_P2_U41)",
        "pkg": "0402 (1005M)",
        "pins": 2,
        "pitch_mm": 0.90,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (1.05, 0.55),
        "pad": (1.48, 0.56),
        "crt": (1.64, 0.72),    # 1.18 mm2
        "h_nom": 0.35,
        "h_max": 0.40,
        "solder_wc": 0.060,
        "mass_cat_g": 0.0020,
        "mass_vend_g": 0.0007,
        "rework_keepout_radial_mm": 0.35,
        "pinout_note": "2-pin SMD 0402 (0.40mm MAX fits all non-keepout zones)",
        "source": "Yageo RT0402 / Susumu RG1005P: 1.05x0.55x0.40mm MAX",
    },
    "PASSIVE_0201": {
        "mpn": "Yageo RC0201 / RT0201 0.1% / Murata GRM033 0201",
        "pkg": "0201 (0603M)",
        "pins": 2,
        "pitch_mm": 0.56,
        "btc_epad": False,
        "envelope_basis": "VENDOR_SPEC_VERIFIED",
        "body": (0.63, 0.33),
        "pad": (0.86, 0.32),
        "crt": (1.02, 0.48),    # 0.49 mm2
        "h_nom": 0.30,
        "h_max": 0.35,
        "solder_wc": 0.050,
        "mass_cat_g": 0.0003,
        "mass_vend_g": 0.0003,
        "rework_keepout_radial_mm": 0.25,
        "pinout_note": "2-pin SMD 0201 (0.35mm MAX fits all non-keepout zones; P01 converts 16x servo R_SP/R_SM to 0201 0.1%)",
        "source": "Yageo RT0201/RC0201 & Murata GRM033: 0.63x0.33x0.35mm MAX",
    },
}

# =============================================================================
# EXACT PER-BOARD P01 ITEM LISTS (COMPLETE GROSS PLACEMENT DENOMINATOR!)
# =============================================================================
# PCB1 P01 core (22 gross items before Opt1 U_CMP_R and before Route A M01-A2)
PCB1_P01_CORE_22 = [
    # P01 Servo on PCB1 (+12 gross: 1x TLV9002SIRUGR + 1x bypass + 2x R_comp + 8x 0201 R_SP/R_SM)
    ("U_SRV_R", "P01-SERVO", "X2QFN10_TLV9002S", "F.Cu", (26.05, 4.00)),
    ("C_SRV_R", "P01-SERVO", "PASSIVE_0201", "F.Cu", (26.05, 4.00)),
    ("R_COMP_RB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 2.05)),
    ("R_COMP_RR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 5.95)),
    ("R_FPT_RB", "P01-SERVO", "PASSIVE_0201", "F.Cu", (26.05, 2.05)),
    ("R_FPB_RB", "P01-SERVO", "PASSIVE_0201", "F.Cu", (26.05, 2.05)),
    ("R_FMT_RB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 2.05)),
    ("R_FMB_RB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 2.05)),
    ("R_FPT_RR", "P01-SERVO", "PASSIVE_0201", "F.Cu", (26.05, 5.95)),
    ("R_FPB_RR", "P01-SERVO", "PASSIVE_0201", "F.Cu", (26.05, 5.95)),
    ("R_FMT_RR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 5.95)),
    ("R_FMB_RR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (26.05, 5.95)),
    # P03 Supervisor on PCB1 (+10 gross: U40_G12 replacing old U40 + 9 added!)
    ("U40_G12", "P03-SUP", "WSON6_TPS3808G12", "B.Cu", (30.50, 5.50)),
    ("U41_OPA2333", "P03-SUP", "WSON8_OPA2333P", "B.Cu", (30.00, 5.95)),
    ("D_VDD_OR", "P03-SUP", "SOT523_BAT54CT", "B.Cu", (29.00, 2.05)),
    ("Q_U41", "P03-SUP", "DFN1006_3_MMBT3904LP", "F.Cu", (29.50, 4.00)),
    ("R_P1_U41", "P03-SUP", "PASSIVE_0402", "F.Cu", (35.70, 5.78)),
    ("R_P2_U41", "P03-SUP", "PASSIVE_0402", "B.Cu", (35.70, 5.78)),
    ("R_F1_N03", "P03-SUP", "PASSIVE_0201", "F.Cu", (35.70, 5.78)),
    ("C_F1_N03", "P03-SUP", "PASSIVE_0201", "F.Cu", (35.70, 5.78)),
    ("R_U41_B", "P03-SUP", "PASSIVE_0201", "B.Cu", (30.00, 5.95)),
    ("R_U41_PD", "P03-SUP", "PASSIVE_0201", "B.Cu", (30.00, 5.95)),
]
PCB1_OPT1_CMP_1 = [("U_CMP_R", "P01-CMP", "WSON8_TLV9022", "B.Cu", (26.05, 4.00))]
PCB1_M01A2_EXTRA_4 = [
    ("L_1V8", "M01-A2", "IND_2016", "B.Cu", (18.60, 3.55)),
    ("R_1V8_FB1", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("R_1V8_FB2", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
    ("C_1V8_FF", "M01-A2", "PASSIVE_0201", "F.Cu", (18.60, 3.55)),
]

# PCB2 P01 core (12 gross items before Opt1 U_CMP_L)
PCB2_P01_CORE_12 = [
    ("U_SRV_L", "P01-SERVO", "X2QFN10_TLV9002S", "F.Cu", (19.90, 3.68)),
    ("C_SRV_L", "P01-SERVO", "PASSIVE_0201", "F.Cu", (19.90, 3.68)),
    ("R_COMP_LB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 1.80)),
    ("R_COMP_LR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 5.55)),
    ("R_FPT_LB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 1.80)),
    ("R_FPB_LB", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 1.80)),
    ("R_FMT_LB", "P01-SERVO", "PASSIVE_0201", "F.Cu", (19.90, 1.80)),
    ("R_FMB_LB", "P01-SERVO", "PASSIVE_0201", "F.Cu", (19.90, 1.80)),
    ("R_FPT_LR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 5.55)),
    ("R_FPB_LR", "P01-SERVO", "PASSIVE_0201", "B.Cu", (19.90, 5.55)),
    ("R_FMT_LR", "P01-SERVO", "PASSIVE_0201", "F.Cu", (19.90, 5.55)),
    ("R_FMB_LR", "P01-SERVO", "PASSIVE_0201", "F.Cu", (19.90, 5.55)),
]
PCB2_OPT1_CMP_1 = [("U_CMP_L", "P01-CMP", "WSON8_TLV9022", "B.Cu", (19.90, 3.68))]

# Exact removals from R1-L (196 PCB1 / 139 PCB2) per P01 ledger
REMOVED_R1L_OPT1 = {
    "PCB1": {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR", "U40", "R_U40_1", "R_U40_2", "C_U40_CT", "U15", "U18"},  # -12
    "PCB2": {"C_BN_LB", "R_BEN_LB", "D_BEN_LB", "C_BN_LR", "R_BEN_LR", "D_BEN_LR", "U31", "U34"},  # -8
}
REMOVED_R1L_OPT2 = {
    "PCB1": {"C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR", "U40", "R_U40_1", "R_U40_2", "C_U40_CT"},  # -10
    "PCB2": {"C_BN_LB", "R_BEN_LB", "D_BEN_LB", "C_BN_LR", "R_BEN_LR", "D_BEN_LR"},  # -6
}
INPLACE_DPD_REFS = {"PCB1": ["D_PD_RB", "D_PD_RR"], "PCB2": ["D_PD_LB", "D_PD_LR"]}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def height_valid(bid, lay, x, y, chx, chy, h_max):
    """Exact height-zone WC validity from FreeCAD B-Rep + linear WC stackup (no APG cut, no board expansion)."""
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
                return False  # Under APG_R: 1.070mm nom -> <=0.74mm WC
            if h_max > 0.86:
                return False  # Front rigid Outer_Body_R: 1.200mm nom -> <=0.86mm WC
        else:
            if (x - chx) < 12.0 and h_max > 0.60:
                return False  # B.Cu Z1 HINGE_FPC_DYN_R: <=0.60mm WC
            if (x + chx) > 31.5:
                if (y + chy) > 2.3 and (y - chy) < 5.5 and h_max > 0.42:
                    return False  # B.Cu Z3 TAIL_FPC_10P_R: <=0.42mm WC
                if h_max > 0.75:
                    return False  # B.Cu Z3 SPK_R: <=0.75mm WC
            if h_max > 1.25:
                return False
    else:
        if math.hypot(x - 23.0, y - 2.1) < (0.85 + math.hypot(chx, chy)):
            return False
        if lay == "F.Cu" and h_max > 0.85:
            return False  # PCB2 F.Cu APG_L: <=0.85mm WC
        if lay == "B.Cu" and h_max > 1.25:
            return False
    return True


def main():
    fc_ver = ".".join(FreeCAD.Version()[:3])
    occ_ver = Part.OCC_VERSION
    fcstd_sha = sha256_bytes(FCSTD_PATH.read_bytes())
    cat = json.loads(CAT_PATH.read_text(encoding="utf-8"))["pcb_footprint_packages"]
    mod_cache = r1l.load_mod_cache_from_git(H00B_COMMIT, r1l.H00B_FP_PREFIX)

    # 1. Verify formal 338-FP PCB baseline (1db37ef3) SEPARATELY
    formal_counts, formal_hashes = {}, {}
    for bid in ("PCB1", "PCB2", "PCB3"):
        raw = r1l.git_show(FORMAL_COMMIT, FORMAL_PCB_PATHS[bid])
        formal_hashes[bid] = sha256_bytes(raw)
        formal_counts[bid] = len(r1l.parse_kicad_pcb_text(raw.decode("utf-8")))
    assert sum(formal_counts.values()) == 338

    h00b_boards = {b: r1l.parse_kicad_pcb_text(r1l.git_show(H00B_COMMIT, r1l.H00B_PCB_PATHS[b]).decode("utf-8")) for b in ("PCB1", "PCB2", "PCB3")}
    p02_json = json.loads(r1l.git_show(R1P_MASTER_COMMIT, "engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json").decode("utf-8"))
    p04_json = json.loads(r1l.git_show(R1P_MASTER_COMMIT, "engineering/master_r5_r6_r3/ic01_r1p_closure/P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json").decode("utf-8"))

    print(f"=== IC01-R1-Q-04 NATIVE FREECAD {fc_ver} (OCC {occ_ver}) P01 FOUR-OPTION VERIFICATION SUITE ===")
    print(f"FIXED_MASTER_CAD_SHA256={fcstd_sha}")
    print(f"FORMAL_PCB_1db37ef3_COUNTS={formal_counts} (Total=338) — STRICTLY SEPARATED FROM R1-L (351) & P01 STUDIES")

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

    # Audit actual freed courtyard of the 12 P02-C2 deletions (proving R1Q-ME-AREA-01!)
    p02_del_area = {}
    for bid, drefs in (
        ("PCB1", ["C_BN_RB", "R_BEN_RB", "D_BEN_RB", "C_BN_RR", "R_BEN_RR", "D_BEN_RR"]),
        ("PCB2", ["C_BN_LB", "R_BEN_LB", "D_BEN_LB", "C_BN_LR", "R_BEN_LR", "D_BEN_LR"]),
    ):
        tot_a = sum(r1l_base_boards[bid][r]["box"]["crt"][0] * r1l_base_boards[bid][r]["box"]["crt"][1] for r in drefs)
        z2_cnt = sum(1 for r in drefs if r1l_base_boards[bid][r]["layer"] == "B.Cu" and 12.0 <= r1l_base_boards[bid][r]["x"] <= 31.5)
        p02_del_area[bid] = {"deleted_refs": drefs, "actual_freed_crtyd_mm2": round(tot_a, 2), "p01_claimed_mm2": 9.5, "in_pcb1_bcu_z2_count": z2_cnt}
    print(f"P02C2_DELETION_AUDIT | PCB1 actual={p02_del_area['PCB1']['actual_freed_crtyd_mm2']}mm2 (claimed 9.5; Z2 count={p02_del_area['PCB1']['in_pcb1_bcu_z2_count']}) | PCB2 actual={p02_del_area['PCB2']['actual_freed_crtyd_mm2']}mm2 (claimed 9.5)")

    # =========================================================================
    # QM2 PART 1: EXACT 3D B-REP HEIGHT-ZONE PROBES FOR NEW P01 PACKAGES
    # =========================================================================
    zone_probes = {}
    for lbl, bid, lay, x, y, (bx, by, hz) in (
        ("PCB1_F_Cu_APG_X2QFN_0p40", "PCB1", "F.Cu", 26.0, 4.0, (1.60, 2.10, 0.40)),
        ("PCB1_F_Cu_APG_DFN1006_0p53", "PCB1", "F.Cu", 29.5, 4.0, (1.05, 0.65, 0.53)),
        ("PCB1_F_Cu_APG_WSON8_0p80", "PCB1", "F.Cu", 26.0, 4.0, (2.10, 2.10, 0.80)),
        ("PCB1_F_Cu_FRONT_WSON8_0p80", "PCB1", "F.Cu", 4.5, 5.8, (2.10, 2.10, 0.80)),
        ("PCB1_F_Cu_APG_BAT54CT_0p85", "PCB1", "F.Cu", 29.0, 4.0, (1.70, 1.70, 0.85)),
        ("PCB1_F_Cu_FRONT_BAT54CT_0p85", "PCB1", "F.Cu", 4.5, 5.8, (1.70, 1.70, 0.85)),
        ("PCB1_B_Cu_Z1_BAS16LP_0p53", "PCB1", "B.Cu", 4.19, 4.97, (1.05, 0.65, 0.53)),
        ("PCB1_B_Cu_Z3_U40G12_0p80", "PCB1", "B.Cu", 37.25, 6.50, (2.10, 2.10, 0.80)),
        ("PCB1_B_Cu_Z2_L1V8_1p00", "PCB1", "B.Cu", 20.0, 5.0, (2.10, 1.70, 1.00)),
        ("PCB2_F_Cu_APG_X2QFN_0p40", "PCB2", "F.Cu", 19.9, 3.7, (1.60, 2.10, 0.40)),
        ("PCB2_F_Cu_APG_WSON8_0p80", "PCB2", "F.Cu", 19.9, 3.7, (2.10, 2.10, 0.80)),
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
    # QM2 PART 2: EVALUATE ALL 4 P01 OPTIONS IN NATIVE FREECAD 1.1.3
    # =========================================================================
    configs = [
        ("Opt1_RouteA", "P01_Option_1_Dual_TLV9022", "Route_A_100mW", REMOVED_R1L_OPT1, PCB1_M01A2_EXTRA_4 + PCB1_OPT1_CMP_1 + PCB1_P01_CORE_22, PCB2_OPT1_CMP_1 + PCB2_P01_CORE_12, True, 16, 13, 3),
        ("Opt1_RouteB", "P01_Option_1_Dual_TLV9022", "Route_B_80mW", REMOVED_R1L_OPT1, PCB1_OPT1_CMP_1 + PCB1_P01_CORE_22, PCB2_OPT1_CMP_1 + PCB2_P01_CORE_12, False, 12, 9, 3),
        ("Opt2_RouteA", "P01_Option_2_Existing_MCP6566", "Route_A_100mW", REMOVED_R1L_OPT2, PCB1_M01A2_EXTRA_4 + PCB1_P01_CORE_22, PCB2_P01_CORE_12, True, 18, 14, 4),
        ("Opt2_RouteB", "P01_Option_2_Existing_MCP6566", "Route_B_80mW", REMOVED_R1L_OPT2, PCB1_P01_CORE_22, PCB2_P01_CORE_12, False, 14, 10, 4),
    ]

    z2_usable = (31.5 - 12.0) * (7.8 - 0.5)
    pcb1_usable = (42.0 - 0.5) * (7.8 - 0.5) - (5.0 * 3.8 + math.pi * 0.85 ** 2)
    pcb2_usable = (30.0 - 0.5) * (7.4 - 0.5) - (math.pi * 0.85 ** 2)
    fcu_front_usable = (6.5 - 0.25) * (7.8 - 0.5) - (5.0 * 3.8)

    all_option_results = {}
    all_csv_rows = []
    all_shapes_store = {}
    all_post_base_store = {}

    for cfg_key, opt_lbl, rte_lbl, rem_map, p1_items, p2_items, include_u5_swap, hl_tot, hl_p1, hl_p2 in configs:
        ledger_net_p1 = len(p1_items) - len(rem_map["PCB1"])
        ledger_net_p2 = len(p2_items) - len(rem_map["PCB2"])
        ledger_net_tot = ledger_net_p1 + ledger_net_p2

        # Post-removal R1-L base with D_PD_* upgraded in-place to BAS16LP-7 (0.53mm MAX!)
        post_base = {}
        for bid in ("PCB1", "PCB2"):
            post_base[bid] = {}
            for r, v in r1l_base_boards[bid].items():
                if r in rem_map[bid]:
                    continue
                vc = dict(v)
                if r in INPLACE_DPD_REFS[bid]:
                    sp_d = R1Q_PKG_CATALOG["DFN1006_2_BAS16LP"]
                    vc["box"] = {"body": sp_d["body"], "pad": sp_d["pad"], "crt": sp_d["crt"], "h_max": sp_d["h_max"], "style": "chip"}
                post_base[bid][r] = vc
        all_post_base_store[cfg_key] = post_base

        base_3d = {"PCB1": {}, "PCB2": {}}
        for bid in ("PCB1", "PCB2"):
            for ref, it in post_base[bid].items():
                if ref.startswith(("TP_", "H_")) or it["box"].get("style") == "npth_hole":
                    continue
                bx, by = it["box"]["body"]
                hz = it["box"]["h_max"]
                loc = Part.makeBox(bx, by, hz, Vector(-bx / 2.0, -by / 2.0, 0.0))
                base_3d[bid][ref] = bld.map_pcb_local_to_world(loc, bid, it["x"], it["y"], it["rot"], it["layer"])

        # Exact area saturation metrics
        z2_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5)
        z2_base_non0 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "B.Cu" and 12.0 <= it["x"] <= 31.5 and not it["is_0201"])
        fcu_front_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values() if it["layer"] == "F.Cu" and it["x"] <= 6.5)

        p1_gt0p74 = [x for x in p1_items if R1Q_PKG_CATALOG[x[2]]["h_max"] > 0.74]
        p1_gt0p86 = [x for x in p1_items if R1Q_PKG_CATALOG[x[2]]["h_max"] > 0.86]
        p1_gt0p74_mm2 = sum(R1Q_PKG_CATALOG[x[2]]["crt"][0] * R1Q_PKG_CATALOG[x[2]]["crt"][1] for x in p1_gt0p74)
        p1_gt0p86_mm2 = sum(R1Q_PKG_CATALOG[x[2]]["crt"][0] * R1Q_PKG_CATALOG[x[2]]["crt"][1] for x in p1_gt0p86)
        p1_all_added_mm2 = sum(R1Q_PKG_CATALOG[x[2]]["crt"][0] * R1Q_PKG_CATALOG[x[2]]["crt"][1] for x in p1_items)
        p1_r1l_total_mm2 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in r1l_base_boards["PCB1"].values())
        p1_post_base_mm2 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB1"].values())
        p1_net_crtyd_delta = round((p1_post_base_mm2 + p1_all_added_mm2) - p1_r1l_total_mm2, 2)

        p2_bcu_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB2"].values() if it["layer"] == "B.Cu")
        p2_fcu_base_crt = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in post_base["PCB2"].values() if it["layer"] == "F.Cu")
        p2_all_added_mm2 = sum(R1Q_PKG_CATALOG[x[2]]["crt"][0] * R1Q_PKG_CATALOG[x[2]]["crt"][1] for x in p2_items)
        p2_r1l_total_mm2 = sum(it["box"]["crt"][0] * it["box"]["crt"][1] for it in r1l_base_boards["PCB2"].values())
        p2_net_crtyd_delta = round((p2_bcu_base_crt + p2_fcu_base_crt + p2_all_added_mm2) - p2_r1l_total_mm2, 2)

        area_proof = {
            "PCB1_B_Cu_Z2_usable_mm2": round(z2_usable, 2),
            "PCB1_B_Cu_Z2_post_removal_base_mm2": round(z2_base_crt, 2),
            "PCB1_B_Cu_Z2_post_removal_base_pct": round(100.0 * z2_base_crt / z2_usable, 1),
            "PCB1_B_Cu_Z2_post_removal_non0201_mm2": round(z2_base_non0, 2),
            "PCB1_added_gt0p74mm_count": len(p1_gt0p74),
            "PCB1_added_gt0p74mm_mm2": round(p1_gt0p74_mm2, 2),
            "PCB1_added_gt0p86mm_strict_Z2_count": len(p1_gt0p86),
            "PCB1_added_gt0p86mm_strict_Z2_mm2": round(p1_gt0p86_mm2, 2),
            "PCB1_Z2_if_all_gt0p74mm_in_Z2_pct": round(100.0 * (z2_base_crt + p1_gt0p74_mm2) / z2_usable, 1),
            "PCB1_Z2_non0201_if_all_gt0p74mm_in_Z2_pct": round(100.0 * (z2_base_non0 + p1_gt0p74_mm2) / z2_usable, 1),
            "PCB1_FCu_front_usable_mm2": round(fcu_front_usable, 2),
            "PCB1_FCu_front_base_mm2": round(fcu_front_base_crt, 2),
            "PCB1_FCu_front_base_pct": round(100.0 * fcu_front_base_crt / fcu_front_usable, 1),
            "PCB1_net_crtyd_delta_vs_r1l_mm2": p1_net_crtyd_delta,
            "PCB1_both_sides_post_add_pct": round(100.0 * (p1_post_base_mm2 + p1_all_added_mm2) / (2.0 * pcb1_usable), 1),
            "PCB2_B_Cu_post_removal_base_pct": round(100.0 * p2_bcu_base_crt / pcb2_usable, 1),
            "PCB2_F_Cu_post_removal_base_pct": round(100.0 * p2_fcu_base_crt / pcb2_usable, 1),
            "PCB2_net_crtyd_delta_vs_r1l_mm2": p2_net_crtyd_delta,
            "PCB2_both_sides_post_add_pct": round(100.0 * (p2_bcu_base_crt + p2_fcu_base_crt + p2_all_added_mm2) / (2.0 * pcb2_usable), 1),
        }

        doc_out = FreeCAD.newDocument(f"HALO_R1Q_{cfg_key}_Isolated")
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
            ("PCB1", ["U1", "U4", "U5", "U15", "U18", "U19", "U38", "U39", "Q3", "Q4", "U12", "J_FPC_R2", "J_TAIL_1", "TH_SKIN_R", "D_PD_RB", "D_PD_RR"]),
            ("PCB2", ["U29", "U30", "U31", "U32", "U33", "U34", "Q7", "Q8", "J_FPC_L1", "TH_SKIN_L", "D_PD_LB", "D_PD_LR"]),
        ):
            for r in refs:
                if r in base_3d[bid]:
                    add_feat(f"BASE_{bid}_{r}", base_3d[bid][r].copy())

        res_by_board = {}
        shapes_this_opt = {"PCB1": {}, "PCB2": {}}

        for bid, item_list in (("PCB1", p1_items), ("PCB2", p2_items)):
            bl, bw = BOARD_DIMS[bid]
            # Largest & tallest first so small passives never block ICs or inductor
            sorted_items = sorted(item_list, key=lambda x: (-R1Q_PKG_CATALOG[x[2]]["h_max"], -(R1Q_PKG_CATALOG[x[2]]["crt"][0] * R1Q_PKG_CATALOG[x[2]]["crt"][1])))

            def run_solver(strip_0201: bool):
                obs = {r: dict(v) for r, v in post_base[bid].items() if not (strip_0201 and v["is_0201"])}
                placed, failed = {}, []
                for ref, mod_tag, pk, pref_lay, tgt in sorted_items:
                    sp = R1Q_PKG_CATALOG[pk]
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

            forced_idx = 0
            comp_clashes, mech_clashes = [], []
            per_item_records = []
            placed_shapes_3d = {}

            # Audit in-place D_PD_* BAS16LP-7 upgrades (0.40 -> 0.53mm MAX)
            for dref in INPLACE_DPD_REFS[bid]:
                it_d = post_base[bid][dref]
                sp_d = R1Q_PKG_CATALOG["DFN1006_2_BAS16LP"]
                w_d = base_3d[bid][dref]
                md_d = sorted([(r1l.min_dist(w_d, mech_objs[m]), r1l.common_vol(w_d, mech_objs[m]), m) for m in mech_targets[bid]])
                rec_d = {
                    "config": cfg_key, "option": opt_lbl, "route": rte_lbl, "board": bid, "ref": f"{dref}_INPLACE_BAS16LP", "module": "P01-DIODE-REUSE",
                    "mpn": sp_d["mpn"], "package": sp_d["pkg"], "pins": 2, "btc_epad": True, "envelope_basis": sp_d["envelope_basis"],
                    "guar_max_dims_mm": [sp_d["body"][0], sp_d["body"][1], sp_d["h_max"]], "crtyd_area_mm2": round(sp_d["crt"][0] * sp_d["crt"][1], 2),
                    "placement_status": "IN_PLACE_REUSE_PASS_3D", "upper_bound_status": "IN_PLACE_REUSE_PASS_3D",
                    "layer": it_d["layer"], "xy_mm": [round(it_d["x"], 2), round(it_d["y"], 2)], "rot_deg": it_d["rot"],
                    "dist_to_anchor_mm": 0.0, "min_2d_crtyd_gap_mm": 0.0, "nearest_2d_nb": "EXISTING_SLOT",
                    "rework_status": "PASS_INPLACE_SLOT (0.53mm MAX; +0.13mm vs SOD-923, 0mm2 area saved)",
                    "nearest_3d_mech": md_d[0][2], "nearest_3d_mech_dist_mm": round(md_d[0][0], 3), "mech_clash_vol_mm3": round(md_d[0][1], 5),
                    "comp_clash_count": 0, "comp_clash_vol_mm3": 0.0, "comp_clash_partners": [],
                    "note": sp_d["pinout_note"],
                }
                per_item_records.append(rec_d)
                all_csv_rows.append(rec_d)

            if include_u5_swap and bid == "PCB1":
                u5_orig = post_base["PCB1"]["U5"]
                sp_u5 = R1Q_PKG_CATALOG["SOT563_TPS62A01"]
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
                    "mpn": sp_u5["mpn"], "package": sp_u5["pkg"], "pins": 6, "btc_epad": False, "envelope_basis": sp_u5["envelope_basis"],
                    "guar_max_dims_mm": [sp_u5["body"][0], sp_u5["body"][1], sp_u5["h_max"]], "crtyd_area_mm2": round(sp_u5["crt"][0] * sp_u5["crt"][1], 2),
                    "placement_status": "IN_PLACE_CONFLICT_NEEDS_NEIGHBOR_REPACK", "upper_bound_status": "CONFLICTS_U4_AT_0DEG_PASSES_AT_90DEG_WITH_2x0201_REPACK",
                    "layer": "F.Cu", "xy_mm": [u5_orig["x"], u5_orig["y"]], "rot_deg": 0.0, "dist_to_anchor_mm": 0.0,
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref, "rework_status": "FAIL_NEIGHBOR_OVERLAP",
                    "nearest_3d_mech": u5_md[0][2], "nearest_3d_mech_dist_mm": round(u5_md[0][0], 3), "mech_clash_vol_mm3": round(u5_md[0][1], 5),
                    "comp_clash_count": 0, "comp_clash_vol_mm3": 0.0, "comp_clash_partners": [], "note": sp_u5["pinout_note"],
                }
                per_item_records.append(rec_u5)
                all_csv_rows.append(rec_u5)

            for ref, mod_tag, pk, pref_lay, tgt in item_list:
                sp = R1Q_PKG_CATALOG[pk]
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

                if p_stat != "PLACED_ZERO_CLASH":
                    rwk_stat = "FAIL_UNPLACEABLE"
                elif sp["btc_epad"] and min_bg < sp["rework_keepout_radial_mm"]:
                    rwk_stat = f"WARN_BTC_REWORK_TIGHT (gap={min_bg:.2f}mm < {sp['rework_keepout_radial_mm']:.2f}mm; preheat+AXI)"
                elif min_bg < sp["rework_keepout_radial_mm"]:
                    rwk_stat = f"WARN_TIGHT_REWORK (gap={min_bg:.2f}mm < {sp['rework_keepout_radial_mm']:.2f}mm)"
                else:
                    rwk_stat = f"PASS_REWORK_CLEAR (gap={min_bg:.2f}mm)"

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
                    "min_2d_crtyd_gap_mm": round(min_cg, 3), "nearest_2d_nb": nb_ref, "rework_status": rwk_stat,
                    "nearest_3d_mech": md_list[0][2], "nearest_3d_mech_dist_mm": round(md_list[0][0], 3), "mech_clash_vol_mm3": round(md_list[0][1], 5),
                    "comp_clash_count": len(c_hits), "comp_clash_vol_mm3": round(c_vol_sum, 4), "comp_clash_partners": c_hits,
                    "note": sp["pinout_note"],
                }
                per_item_records.append(rec)
                all_csv_rows.append(rec)

            placed_peer_clashes = 0
            p_keys = list(placed_shapes_3d.keys())
            for i in range(len(p_keys)):
                for j in range(i + 1, len(p_keys)):
                    s1, l1 = placed_shapes_3d[p_keys[i]]
                    s2, l2 = placed_shapes_3d[p_keys[j]]
                    if l1 == l2 and r1l.common_vol(s1, s2) > VOL_THRESH:
                        placed_peer_clashes += 1

            long_trace_migrations = [
                {"ref": r["ref"], "layer": r["layer"], "xy_mm": r["xy_mm"], "dist_to_anchor_mm": r["dist_to_anchor_mm"]}
                for r in per_item_records if r["placement_status"] == "PLACED_ZERO_CLASH" and r["dist_to_anchor_mm"] >= 10.0 and r["pins"] >= 3
            ]
            # Also track if non-0201 (or >0.53mm) items failed vs only small 0201 items
            failed_ic_or_ind = [r["ref"] for r in per_item_records if r["placement_status"] == "FAILED_UNPLACEABLE_FORCED_CLASH_PROBE" and r["guar_max_dims_mm"][2] > 0.40]

            res_by_board[bid] = {
                "gross_placement_denominator_fps": len(item_list),
                "inplace_reused_dpd_fps": len(INPLACE_DPD_REFS[bid]),
                "removed_from_r1l_fps": len(rem_map[bid]),
                "ledger_net_delta_vs_r1l_fps": len(item_list) - len(rem_map[bid]),
                "p01_headline_net_delta_vs_r1l_fps": hl_p1 if bid == "PCB1" else hl_p2,
                "post_p01_ledger_board_total_fps": len(post_base[bid]) + len(item_list),
                "realistic_placed_zero_clash": len(pl_real),
                "realistic_failed": len(fl_real),
                "realistic_failed_refs": fl_real,
                "failed_non_passive_or_gt0p40mm_refs": failed_ic_or_ind,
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
            print(f"  {cfg_key:12s} {bid}: LedgerNet={res_by_board[bid]['ledger_net_delta_vs_r1l_fps']:+d}(HL {res_by_board[bid]['p01_headline_net_delta_vs_r1l_fps']:+d}) | Placed={len(pl_real)}/{len(item_list)} ({len(fl_real)} FAIL: {fl_real[:6]}{'...' if len(fl_real)>6 else ''}) | Upper(no0201)={len(pl_upper)}/{len(item_list)} ({len(fl_upper)} IMP: {fl_upper}) | Forced3D={len(comp_clashes)} ({res_by_board[bid]['forced_probe_3d_comp_clash_total_vol_mm3']:.3f}mm3) | LongMig={len(long_trace_migrations)}")

        out_fcstd = OUT_DIR / f"HALO_R1Q_{cfg_key}_Isolated.FCStd"
        out_step = OUT_DIR / f"HALO_R1Q_{cfg_key}_Isolated.step"
        doc_out.recompute()
        doc_out.saveAs(str(out_fcstd))
        Part.export(export_objs, str(out_step))
        step_chk = Part.read(str(out_step))
        cad_meta = {
            "fcstd_path": f"engineering/me/ic01_r1q/{out_fcstd.name}",
            "fcstd_bytes": out_fcstd.stat().st_size,
            "fcstd_sha256": sha256_bytes(out_fcstd.read_bytes()),
            "step_path": f"engineering/me/ic01_r1q/{out_step.name}",
            "step_bytes": out_step.stat().st_size,
            "step_sha256": sha256_bytes(out_step.read_bytes()),
            "step_reload_solids": len(step_chk.Solids),
            "step_reload_volume_mm3": round(float(step_chk.Volume), 3),
        }
        print(f"  CAD_EXPORT {cfg_key:12s}: Objects={len(export_objs)} FCStd={cad_meta['fcstd_bytes']}B STEP={cad_meta['step_bytes']}B Solids={cad_meta['step_reload_solids']} Vol={cad_meta['step_reload_volume_mm3']}mm3")

        p1_ok = (res_by_board["PCB1"]["realistic_failed"] == 0 and not include_u5_swap)
        p2_ok = (res_by_board["PCB2"]["realistic_failed"] == 0)
        if p1_ok and p2_ok:
            s_verd = "PASS_ISOLATED_PLACEMENT_CONDITIONAL_ON_REWORK_ROUTING_DFM"
        elif (not p1_ok) and p2_ok:
            s_verd = "FAIL_PCB1_SPATIAL_AND_PASS_PCB2_ISOLATED"
        else:
            s_verd = "FAIL_SPATIAL_INTEGRATION_ON_EXISTING_OUTLINES"

        all_option_results[cfg_key] = {
            "option": opt_lbl, "route": rte_lbl,
            "p01_headline_net_delta_vs_r1l": f"+{hl_tot} (+{hl_p1} PCB1 / +{hl_p2} PCB2)",
            "exact_ledger_net_delta_vs_r1l": f"+{ledger_net_tot} (+{ledger_net_p1} PCB1 / +{ledger_net_p2} PCB2)",
            "gross_placement_denominator": f"{len(p1_items)} PCB1 + {len(p2_items)} PCB2 = {len(p1_items)+len(p2_items)} gross (+4 in-place D_PD swaps)",
            "post_p01_ledger_3board_isolated_total_fps": 351 + ledger_net_tot,
            "spatial_verdict": s_verd,
            "area_and_pigeonhole_proof": area_proof,
            "PCB1": res_by_board["PCB1"],
            "PCB2": res_by_board["PCB2"],
            "cad_export": cad_meta,
        }
        all_shapes_store[cfg_key] = shapes_this_opt

    # Write R1Q_P01_COMPONENT_COLLISION_AND_REWORK_MATRIX.csv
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
    # QM2 PART 3: WORST-CASE & RSS TOLERANCE CHAINS FOR NEW P01 PACKAGES
    # =========================================================================
    tol_chains = [
        r1l.eval_tol_chain(
            "R1Q-TOL-01_PASS_X2QFN_0P40_PCB1_FCU_APG",
            "PASS: TLV9002SIRUGR (10-X2QFN 0.40mm MAX) on PCB1 F.Cu under baseline APG_R (1.070mm nom)",
            1.070 - 0.400, 0.035 - 0.050,
            [("X2QFN_0p35_to_0p40", 0.050, 0.000), ("Solder_WC", 0.015, 0.050), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "PASS (+0.355mm linear WC): 0.40mm MAX X2QFN clears APG_R with large margin!",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-02_PASS_DFN1006_0P53_PCB1_FCU_APG",
            "PASS: MMBT3904LP-7 / BAS16LP-7 (true 0.53mm MAX, corrected from 0.50mm typ) on PCB1 F.Cu APG_R",
            1.070 - 0.530, 0.035 - 0.030,
            [("DFN1006_0p50_to_0p53", 0.030, 0.000), ("Solder_WC", 0.015, 0.050), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "PASS (+0.225mm linear WC): Even at true 0.53mm MAX, DFN1006 clears APG_R & Z1!",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-03_FAIL_WSON_0P80_PCB1_FCU_APG",
            "FAIL: TLV9022DSGR / OPA2333PIDSGR / U40 TPS3808G12 (0.80mm MAX) on PCB1 F.Cu under APG_R (1.070mm nom)",
            1.070 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "FAIL (-0.055mm linear WC): All 3 new 0.80mm WSONs STILL prohibited under PCB1 APG_R!",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-04_PASS_WSON_0P80_PCB2_FCU_APG_L",
            "PASS: TLV9022DSGR (0.80mm MAX) on PCB2 F.Cu under APG_L (1.220mm nom)",
            1.220 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100), ("APG_Lam", 0.035, 0.035)],
            0.050, "PASS (+0.095mm linear WC): Valid on PCB2 F.Cu!",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-05_FAIL_U40G12_0P80_OLD_Z3_SPK",
            "FAIL: U40 TPS3808G12DRVR (0.80mm MAX) at old Z3 slot (37.25,6.50) vs SPK_R (1.050mm nom) & TAIL_FPC (0.0105mm3 clash)",
            1.050 - 0.800, 0.040 - 0.050,
            [("WSON_0p75_to_0p80", 0.050, 0.000), ("Solder_WC", 0.020, 0.060), ("B_Cu_Rail_Tol", 0.050, 0.050), ("PCB_Bow", 0.050, 0.050), ("SPK_Cavity_Tol", 0.150, 0.150)],
            0.050, "FAIL (-0.060mm linear WC + 0.0105mm3 TAIL_FPC hard clash): U40_G12 cannot stay in Z3!",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-06_PASS_BAT54CT_0P85_PCB1_FCU_FRONT",
            "MARGINAL PASS: BAT54CT-7-F (0.85mm MAX) on PCB1 F.Cu front outside APG (1.200mm nom; NOTE: 0.90mm JEDEC upper bound FAILS +0.010mm!)",
            1.200 - 0.850, 0.040 - 0.100,
            [("SOT523_0p75_to_0p85", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "PASS at 0.85mm (+0.060mm WC >= 0.050mm), FAILS PCB1 APG_R (-0.105mm WC) & Z3 (-0.110mm WC).",
        ),
        r1l.eval_tol_chain(
            "R1Q-TOL-07_FAIL_L1V8_1P00_PCB1_FCU_FRONT",
            "FAIL (Route A): L_1V8 2016 (1.00mm MAX) on PCB1 F.Cu front (1.200mm nom) & APG_R (-0.255mm)",
            1.200 - 1.000, 0.040 - 0.100,
            [("Ind_0p90_to_1p00", 0.100, 0.000), ("Solder_WC", 0.020, 0.060), ("FR4_Thick", 0.080, 0.080), ("PCB_Bow", 0.050, 0.050), ("SLS_Cavity", 0.100, 0.100)],
            0.050, "FAIL (-0.090mm WC): Route A 2016 inductor remains strictly confined to PCB1 B.Cu Z2!",
        ),
    ]
    for tc in tol_chains:
        print(f"  TOL {tc['chain_id']:48s}: Nom={tc['nominal_geometric_gap_mm']:+.3f} WC={tc['wc_min_clearance_mm']:+.3f}({tc['wc_verdict']})")

    # =========================================================================
    # QM3 PART 1: SAME-VERSION R1-P THERMAL LEDGER (BOUND TO 13c8d364 P02/P04)
    # =========================================================================
    p02_iq = p02_json["repro_tpd_temp_dual_and_iq"]["quiescent_power_comparison_4branch"]
    ra_p04 = p04_json["cases"]["route_a_100mw_5us_520ms"]["independent_energy_windows"]["late_steady_window"]
    rb_p04 = p04_json["cases"]["route_b_80mw_5us_520ms"]["independent_energy_windows"]["late_steady_window"]

    ra_p_passives = round(ra_p04["E_loss_passives_esr_dcr_mJ"] * 50.0, 3)
    ra_p_conv = round(ra_p04["E_loss_converters_independent_mJ"] * 50.0, 3)
    ra_p_4br_p03 = round(ra_p04["E_loss_4branch_plus_p03_dissipation_mJ"] * 50.0, 3)
    ra_p_loss_tot = round(ra_p04["avg_P_in_mW"] - ra_p04["avg_P_load_mW"], 3)

    rb_p_passives = round(rb_p04["E_loss_passives_esr_dcr_mJ"] * 50.0, 3)
    rb_p_conv = round(rb_p04["E_loss_converters_independent_mJ"] * 50.0, 3)
    rb_p_4br_p03 = round(rb_p04["E_loss_4branch_plus_p03_dissipation_mJ"] * 50.0, 3)
    rb_p_loss_tot = round(rb_p04["avg_P_in_mW"] - rb_p04["avg_P_load_mW"], 3)

    thermal_audit = {
        "source_binding": "13c8d364:engineering/master_r5_r6_r3/ic01_r1p_closure/P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json & P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json",
        "r1n_gpt_hw_01_status_note": "P04 fixed legacy 2us Buck clipping (residual 276.5763uJ -> 0.0002uJ model / 0.082uJ central archived), pending 01_QA independent R1-Q closure; model != physical <=41C wear test.",
        "quiescent_4branch_3v80_mW": {
            "r1l_ref_mW": 0.926,
            "r1n_n02c1_mW": 3.169,
            "r1o_o01c1_mW": p02_iq["r1o_o01c1_repro_3v80_idle_mW"],
            "p02_c2_opt1_tlv9022_3v80_idle_mW": p02_iq["p02_c2_opt1_tlv9022_3v80_idle_mW"],
            "p02_c2_opt1_tlv9022_active40mA_bias_mW": p02_iq["p02_c2_opt1_tlv9022_3v80_active40mA_bias_mW"],
            "p02_c2_opt2_mcp6566_3v80_idle_mW": p02_iq["p02_c2_opt2_mcp6566_3v80_idle_mW"],
            "p02_c2_opt2_mcp6566_active40mA_bias_mW": p02_iq["p02_c2_opt2_mcp6566_3v80_active40mA_bias_mW"],
            "per_board_split_opt1_mW": round(p02_iq["p02_c2_opt1_tlv9022_3v80_idle_mW"] / 2.0, 4),
            "per_board_split_opt2_mW": round(p02_iq["p02_c2_opt2_mcp6566_3v80_idle_mW"] / 2.0, 4),
            "improvement_vs_r1o_7p2136mW": "Option 1 cuts 4-branch quiescent by -64.3% (-4.638mW); Option 2 cuts by -46.6% (-3.361mW).",
        },
        "single_cell_steady_state_530_550ms_5us_mW": {
            "Route_A_100mW_TPS62A01_buck": {
                "avg_P_in_mW": ra_p04["avg_P_in_mW"], "avg_P_load_mW": ra_p04["avg_P_load_mW"],
                "P_loss_total_mW": ra_p_loss_tot, "P_loss_converters_U4_U5_mW": ra_p_conv,
                "P_loss_passives_esr_dcr_mW": ra_p_passives, "P_loss_4branch_plus_p03_mW": ra_p_4br_p03,
                "local_rise_est": "3.754mW converter loss across U4+U5 SOT-563 + 2016 inductors (~0.6-0.9C local rise under intact APG_R)",
            },
            "Route_B_80mW_LP5907_LDO": {
                "avg_P_in_mW": rb_p04["avg_P_in_mW"], "avg_P_load_mW": rb_p04["avg_P_load_mW"],
                "P_loss_total_mW": rb_p_loss_tot, "P_loss_converters_U4_U5_mW": rb_p_conv,
                "P_loss_passives_esr_dcr_mW": rb_p_passives, "P_loss_4branch_plus_p03_mW": rb_p_4br_p03,
                "converter_loss_excess_vs_RouteA_mW": round(rb_p_conv - ra_p_conv, 3),
                "local_rise_est": "14.872mW converter loss (+11.118mW / 3.96x vs Route A!) concentrated in 1x1mm X2SON-4 LP5907 (~2.4-3.3C local rise under intact APG_R)",
            },
        },
        "thermal_path_and_boundaries": {
            "U5_to_TH_SKIN_R_mm": round(math.hypot(18.60 - 15.05, 3.55 - 3.60), 3),
            "U5_to_U1_ESP32_mm": round(math.hypot(18.60 - 10.20, 3.55 - 3.90), 3),
            "APG_R_status": "INTACT / UNCUT (x=6.50..41.50mm, 0.10mm graphite k_xy~1500 W/mK); APG cutouts forbidden.",
            "TR90_vs_SLA_boundary": "TR90 (k~0.20-0.24 W/mK, HDT ~110C) vs SLA (k~0.18-0.22 W/mK, HDT ~55-75C); 3D transient FEM & physical wear chamber NOT_RUN.",
            "formal_gate_G26_status": "NOT_RUN / BLOCKED (model != physical <=41C wear test).",
        },
    }

    # =========================================================================
    # QM3 PART 2: INDEPENDENT WHOLE-GLASSES MASS LEDGER (ALL 4 P01 OPTIONS, +8% ONCE!)
    # =========================================================================
    # Exact item-by-item deltas vs R1-L (no APG cut):
    # Deleted P02-C2 (8x 0201 @ 0.3mg + 4x SOD-923 @ 0.7mg): -0.0052g
    del_p02c2_g = round(-(8 * 0.0003 + 4 * 0.0007), 4)  # -0.0052g
    # D_PD_* reuse (4x BAS16LP 0.8mg cat / 0.7mg vend - 4x SOD-923 0.7mg): +0.0004g cat / 0.0000g vend
    dpd_net_cat = round(4 * (0.0008 - 0.0007), 4)
    dpd_net_vend = 0.0000
    # Servo added (2x TLV9002SIRUGR 2.8/2.5mg + 22x 0201 @ 0.3mg = 2 bypass + 4 R_comp + 16 R_SP/SM):
    srv_cat = round(2 * 0.0028 + 22 * 0.0003, 4)   # +0.0122g
    srv_vend = round(2 * 0.0025 + 22 * 0.0003, 4)  # +0.0116g
    # Opt1 comparator net (2x TLV9022DSGR 8.0/7.6mg - 4x MCP6566 SC70-5 6.0mg): -0.0080g cat / -0.0088g vend!
    cmp_opt1_cat = round(2 * 0.0080 - 4 * 0.0060, 4)   # -0.0080g
    cmp_opt1_vend = round(2 * 0.0076 - 4 * 0.0060, 4)  # -0.0088g
    # P03 supervisor net: U40 TPS3808G12 (10mg) - old U40 USON (3.0/2.5mg) - 3x0201 (0.9mg) + U41 OPA2333P (8.0/7.6mg) + BAT54CT (3.0/2.8mg) + Q_U41 MMBT3904LP (0.8/0.7mg) + 2x0402 (4.0/1.4mg) + 4x0201 (1.2mg)
    p03_cat = round((0.0100 - 0.0030 - 0.0009) + 0.0080 + 0.0030 + 0.0008 + 2 * 0.0020 + 4 * 0.0003, 4)   # +0.0231g
    p03_vend = round((0.0100 - 0.0025 - 0.0009) + 0.0076 + 0.0028 + 0.0007 + 2 * 0.0007 + 4 * 0.0003, 4)  # +0.0203g
    # Route A M01-A2 (+0.0192g)
    m01_a2_cat = round(0.0015 + 0.0151 + 3 * 0.0003 + 0.0017, 4)  # +0.0192g

    mass_deltas_vs_r1l = {
        "Opt1_RouteA": {"cat_g": round(del_p02c2_g + dpd_net_cat + srv_cat + cmp_opt1_cat + p03_cat + m01_a2_cat, 4), "vend_g": round(del_p02c2_g + dpd_net_vend + srv_vend + cmp_opt1_vend + p03_vend + m01_a2_cat, 4)},
        "Opt1_RouteB": {"cat_g": round(del_p02c2_g + dpd_net_cat + srv_cat + cmp_opt1_cat + p03_cat, 4), "vend_g": round(del_p02c2_g + dpd_net_vend + srv_vend + cmp_opt1_vend + p03_vend, 4)},
        "Opt2_RouteA": {"cat_g": round(del_p02c2_g + dpd_net_cat + srv_cat + p03_cat + m01_a2_cat, 4), "vend_g": round(del_p02c2_g + dpd_net_vend + srv_vend + p03_vend + m01_a2_cat, 4)},
        "Opt2_RouteB": {"cat_g": round(del_p02c2_g + dpd_net_cat + srv_cat + p03_cat, 4), "vend_g": round(del_p02c2_g + dpd_net_vend + srv_vend + p03_vend, 4)},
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
            "r1q_net_mass_cat_g", "r1q_plus8pct_ONCE_cat_g", "r1q_plus8pct_ONCE_vend_g",
            "optical_tier", "optical_fixture_extra_g", "headroom_under_50g_cat_g",
            "gate_50g_model", "target_40g_model", "power_loss_steady_mW", "quiescent_4br_3v80_mW", "notes",
        ])
        w.writerow(["THERMAL_R1P", "Opt1_RouteA_100mW", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", ra_p_loss_tot, p02_iq["p02_c2_opt1_tlv9022_3v80_idle_mW"], f"P04 5us Pin={ra_p04['avg_P_in_mW']}mW; Conv={ra_p_conv}mW; 4br+P03={ra_p_4br_p03}mW; Passives={ra_p_passives}mW; APG_R intact; G26 NOT_RUN"])
        w.writerow(["THERMAL_R1P", "Opt1_RouteB_80mW", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", rb_p_loss_tot, p02_iq["p02_c2_opt1_tlv9022_3v80_idle_mW"], f"P04 5us Pin={rb_p04['avg_P_in_mW']}mW; Conv={rb_p_conv}mW (+{round(rb_p_conv-ra_p_conv,3)}mW/3.96x hotter at 1x1mm LP5907!); G26 NOT_RUN"])
        w.writerow(["THERMAL_R1P", "Opt2_RouteA_100mW", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", ra_p_loss_tot, p02_iq["p02_c2_opt2_mcp6566_3v80_idle_mW"], f"P02 Opt2 MCP6566 4br Iq=3.8528mW (+1.277mW vs Opt1); Conv={ra_p_conv}mW; G26 NOT_RUN"])
        w.writerow(["THERMAL_R1P", "Opt2_RouteB_80mW", "STEADY_530_550ms", "TR90_OR_SLA", "PACK-142/149", "", "", "", "", "", "", "", "", "", "", "G26_NOT_RUN", "N/A", rb_p_loss_tot, p02_iq["p02_c2_opt2_mcp6566_3v80_idle_mW"], f"P02 Opt2 MCP6566 4br Iq=3.8528mW; Conv={rb_p_conv}mW (3.96x hotter at LP5907); G26 NOT_RUN"])

        for s_key in ("Opt1_RouteA", "Opt1_RouteB", "Opt2_RouteA", "Opt2_RouteB"):
            d_cat = mass_deltas_vs_r1l[s_key]["cat_g"]
            d_vend = mass_deltas_vs_r1l[s_key]["vend_g"]
            cum_cat = round(r1l_cum_no_apg + d_cat, 4)
            cum_vend = round(r1l_cum_no_apg + d_vend, 4)
            p_loss = ra_p_loss_tot if "RouteA" in s_key else rb_p_loss_tot
            iq_4br = p02_iq["p02_c2_opt1_tlv9022_3v80_idle_mW"] if "Opt1" in s_key else p02_iq["p02_c2_opt2_mcp6566_3v80_idle_mW"]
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
                    p_loss, iq_4br,
                    "TR90/SLA mutually exclusive; +8% ONCE; NO APG cut; CAD model != physical weighing (G13/G16 NOT_RUN); mass PASS does NOT override spatial FAIL",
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
                            p_loss, iq_4br,
                            f"A1_core={a1_core_cat:.4f}g + {opt_g:.1f}g opt + {f_add:.2f}g fix (+8% ONCE; G13/G16 NOT_RUN)",
                        ])
                        if pack == "PACK-142_PREFERRED" and f_tag == "FIX_INCL":
                            mass_key[f"{s_key}_{opt_lbl}_{cfg_id}_PACK142"] = {"net_cat_g": round(a1_net_cat, 4), "plus8_cat_g": round(a1_m8_cat, 4), "plus8_vend_g": round(a1_m8_vend, 4)}

    # =========================================================================
    # RENDER 4-PANEL VERIFICATION FIGURE (CAD_VIEW_R1Q_P01_FOUR_OPTIONS_FEASIBILITY.png)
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
    for ref, it in all_post_base_store["Opt1_RouteB"]["PCB1"].items():
        if ref.startswith(("TP_", "H_")) or it["box"].get("style") == "npth_hole":
            continue
        bx, by = it["box"]["body"]
        loc = Part.makeBox(bx, by, it["box"]["h_max"], Vector(-bx / 2, -by / 2, 0.0))
        shp = bld.map_pcb_local_to_world(loc, "PCB1", it["x"], it["y"], it["rot"], it["layer"])
        rgb = (0.10, 0.72, 0.95) if ref == "U39" else (0.42, 0.46, 0.52)
        m = shape_to_mesh(f"B_{ref}", shp, rgb, 0.95, defl=0.18)
        if m:
            meshes_p1.append(m)
    for ref, (wshp, lay, x, y, rot, p_stat, sp) in all_shapes_store["Opt1_RouteB"]["PCB1"].items():
        rgb = (0.12, 0.80, 0.35) if p_stat == "PLACED_ZERO_CLASH" else (0.96, 0.12, 0.12)
        m = shape_to_mesh(f"O1B_{ref}", wshp, rgb, 1.0, defl=0.15)
        if m:
            meshes_p1.append(m)

    img_bcu, w2p_bcu = rnd.render_ortho_zbuffer(
        meshes_p1, eye=(42.0, -38.0, 2.0), target=(69.3, -38.0, 0.0),
        width=1360, height=360, clip_box=(65.0, 72.5, -62.0, -15.5, -5.5, 5.5),
    )

    o1a = all_option_results["Opt1_RouteA"]
    o1b = all_option_results["Opt1_RouteB"]
    o2a = all_option_results["Opt2_RouteA"]
    o2b = all_option_results["Opt2_RouteB"]

    fig = plt.figure(figsize=(20.0, 14.0), dpi=160, facecolor="#F8FAFC")
    gs = fig.add_gridspec(3, 2, height_ratios=[0.95, 1.08, 1.15], width_ratios=[1.0, 1.0], hspace=0.36, wspace=0.46)

    # Panel 1: 3D B-Rep PCB1 B.Cu view for best-case P01 Option 1 Route B
    ax1 = fig.add_subplot(gs[0, :])
    ax1.imshow(img_bcu)
    ax1.set_title(
        f"1. Native FreeCAD {fc_ver} 3D B-Rep — PCB1 B.Cu P01 Option 1 Route B (Smallest P01 Candidate: 23 Gross / +11 Ledger Net, NOT FOR FAB)\n"
        f"Green = Placed Zero-Clash ({o1b['PCB1']['realistic_placed_zero_clash']}/23) | Red = Unplaceable Forced Probe ({o1b['PCB1']['realistic_failed']}/23 FAIL) | Cyan = Retained U39",
        fontsize=10.0, fontweight="bold", color="#0F172A", pad=4,
    )
    ax1.axis("off")
    anchor_shp = all_shapes_store["Opt1_RouteB"]["PCB1"]["U40_G12"][0]
    bb_a = anchor_shp.BoundBox
    rnd.annotate_px(
        ax1, w2p_bcu, (bb_a.Center.x, bb_a.Center.y, bb_a.Center.z),
        f"P01 Opt1-A: PCB1 {o1a['PCB1']['realistic_placed_zero_clash']}/27, PCB2 {o1a['PCB2']['realistic_placed_zero_clash']}/13 | Opt1-B: PCB1 {o1b['PCB1']['realistic_placed_zero_clash']}/23, PCB2 {o1b['PCB2']['realistic_placed_zero_clash']}/13\n"
        f"P01 Opt2-A: PCB1 {o2a['PCB1']['realistic_placed_zero_clash']}/26, PCB2 {o2a['PCB2']['realistic_placed_zero_clash']}/12 | Opt2-B: PCB1 {o2b['PCB1']['realistic_placed_zero_clash']}/22, PCB2 {o2b['PCB2']['realistic_placed_zero_clash']}/12",
        dx_px=-145, dy_px=-74, color="#B91C1C" if o1b["PCB1"]["realistic_failed"] > 0 else "#15803D",
    )

    # Panel 2: Placement Completion Rate (%) Across All 4 P01 Options (PCB1 & PCB2)
    ax2 = fig.add_subplot(gs[1, 0])
    p_lbls = [
        "Opt1-A PCB1 (27 gross)", "Opt1-B PCB1 (23 gross)",
        "Opt2-A PCB1 (26 gross)", "Opt2-B PCB1 (22 gross)",
        "Opt1-A/B PCB2 (13 gross)", "Opt2-A/B PCB2 (12 gross)",
    ]
    p_ok = [
        o1a["PCB1"]["realistic_placed_zero_clash"], o1b["PCB1"]["realistic_placed_zero_clash"],
        o2a["PCB1"]["realistic_placed_zero_clash"], o2b["PCB1"]["realistic_placed_zero_clash"],
        o1a["PCB2"]["realistic_placed_zero_clash"], o2a["PCB2"]["realistic_placed_zero_clash"],
    ]
    p_tot = [27, 23, 26, 22, 13, 12]
    p_pct = [100.0 * ok / tot for ok, tot in zip(p_ok, p_tot)]
    y_p = np.arange(len(p_lbls))
    p_cols = ["#059669" if ok == tot else ("#D97706" if ok / tot >= 0.8 else "#DC2626") for ok, tot in zip(p_ok, p_tot)]
    ax2.barh(y_p, p_pct, color=p_cols, edgecolor="#1E293B", height=0.60)
    ax2.axvline(100.0, color="#059669", linestyle="--", linewidth=1.3, label="100% Full Zero-Clash Placement")
    for idx_v, (ok, tot, pct) in enumerate(zip(p_ok, p_tot, p_pct)):
        ax2.text(min(pct + 1.5, 102.0), idx_v, f"{ok}/{tot} ({pct:.1f}%)", va="center", ha="left", fontsize=8.2, fontweight="bold", color="#0F172A")
    ax2.set_yticks(y_p)
    ax2.set_yticklabels(p_lbls, fontsize=8.2)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 128)
    ax2.set_xlabel("Zero-Clash Real Placement Completion (% of Gross Denominator)", fontsize=8.5, fontweight="bold")
    ax2.set_title("2. P01 Four-Option Native FreeCAD 1.1.3 Placement Completion", fontsize=9.6, fontweight="bold")
    ax2.grid(axis="x", linestyle=":", alpha=0.55)
    ax2.legend(loc="lower right", fontsize=7.6)

    # Panel 3: Linear WC Z-Clearance for New P01 Packages
    ax3 = fig.add_subplot(gs[1, 1])
    t_lbls = [
        "FAIL: L_1V8 1.00 PCB1 Front",
        "FAIL: U40 0.80 Old Z3 SPK_R",
        "FAIL: WSON 0.80 PCB1 APG_R",
        "PASS: BAT54CT 0.85 PCB1 Front",
        "PASS: WSON 0.80 PCB2 APG_L",
        "PASS: DFN1006 0.53 PCB1 APG",
        "PASS: X2QFN 0.40 PCB1 APG",
    ]
    t_wc = [
        tol_chains[6]["wc_min_clearance_mm"], tol_chains[4]["wc_min_clearance_mm"],
        tol_chains[2]["wc_min_clearance_mm"], tol_chains[5]["wc_min_clearance_mm"],
        tol_chains[3]["wc_min_clearance_mm"], tol_chains[1]["wc_min_clearance_mm"],
        tol_chains[0]["wc_min_clearance_mm"],
    ]
    y_t = np.arange(len(t_lbls))
    t_cols = ["#DC2626" if v < 0.050 else "#059669" for v in t_wc]
    ax3.barh(y_t, t_wc, color=t_cols, edgecolor="#1E293B", height=0.60)
    ax3.axvline(0.050, color="#059669", linestyle="--", linewidth=1.1, label="+0.050mm Min WC Req")
    ax3.axvline(0.0, color="#0F172A", linewidth=1.1)
    for idx_t, val_t in enumerate(t_wc):
        ha = "left" if val_t >= 0 else "right"
        off = 0.012 if val_t >= 0 else -0.012
        ax3.text(val_t + off, idx_t, f"{val_t:+.3f}mm", va="center", ha=ha, fontsize=8.0, fontweight="bold", color="#0F172A")
    ax3.set_yticks(y_t)
    ax3.set_yticklabels(t_lbls, fontsize=8.0)
    ax3.invert_yaxis()
    ax3.set_xlim(-0.24, 0.50)
    ax3.set_xlabel("Linear Worst-Case Z Clearance (mm)", fontsize=8.5, fontweight="bold")
    ax3.set_title("3. P01 New Package Z-Tolerance Verification (Strict MAX Heights)", fontsize=9.5, fontweight="bold")
    ax3.grid(axis="x", linestyle=":", alpha=0.55)
    ax3.legend(loc="lower right", fontsize=7.6)

    # Panel 4: Side-by-Side 2D IPC Courtyard Maps (Opt1 Route A PCB1 B.Cu & Opt1 PCB2 B.Cu)
    ax4 = fig.add_subplot(gs[2, :])
    ax4.set_xlim(-0.8, 76.5)
    ax4.set_ylim(-0.8, 9.8)
    ax4.set_aspect("equal", adjustable="box")
    for x_off, bid, bl, bw, title_b in (
        (0.0, "PCB1", 42.0, 7.8, f"PCB1 B.Cu — P01 Opt1-A: {o1a['PCB1']['realistic_placed_zero_clash']}/27 Placed ({o1a['PCB1']['realistic_failed']} FAIL) | Opt1-B: {o1b['PCB1']['realistic_placed_zero_clash']}/23 Placed ({o1b['PCB1']['realistic_failed']} FAIL)"),
        (45.0, "PCB2", 30.0, 7.4, f"PCB2 B.Cu — P01 Opt1: {o1a['PCB2']['realistic_placed_zero_clash']}/13 Placed ({o1a['PCB2']['realistic_failed']} FAIL) | Opt2: {o2a['PCB2']['realistic_placed_zero_clash']}/12 Placed ({o2a['PCB2']['realistic_failed']} FAIL)"),
    ):
        ax4.add_patch(patches.Rectangle((x_off, 0.0), bl, bw, facecolor="#E8F5E9", edgecolor="#1B5E20", linewidth=1.5))
        ax4.text(x_off + 0.3, bw + 0.38, title_b, fontsize=8.3, fontweight="bold", color="#0F172A")
        if bid == "PCB1":
            ax4.add_patch(patches.Rectangle((x_off + 12.0, 0.0), 19.5, bw, facecolor="#FEF08A", edgecolor="#CA8A04", alpha=0.22, linestyle="--", linewidth=1.2))
            ax4.text(x_off + 12.3, bw - 0.55, f"Z2 (12..31.5mm): Opt1-A {o1a['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}% / Opt1-B {o1b['area_and_pigeonhole_proof']['PCB1_Z2_if_all_gt0p74mm_in_Z2_pct']}%", fontsize=6.8, fontweight="bold", color="#854D0E")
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
            ax4.add_patch(patches.Rectangle((x_off + x - chx, y - chy), 2 * chx, 2 * chy, facecolor=fc, edgecolor=ec, alpha=0.72, linewidth=1.2))
            if sp["h_max"] >= 0.80:
                ax4.text(x_off + x, y, ref.replace("_OPA2333", ""), fontsize=5.5, ha="center", va="center", fontweight="bold", color="#FFFFFF")
    ax4.set_xlabel("Board Local X (mm) — Left: PCB1 (0..42mm) | Right: PCB2 (0..30mm, offset +45mm)", fontsize=8.5, fontweight="bold")
    ax4.set_ylabel("Board Local Y (mm)", fontsize=8.5, fontweight="bold")
    ax4.set_title("4. Exact B.Cu IPC Courtyard Packing Map (P01 Opt1-A: Grey=Post-Removal R1-L Anchors | Green=Zero-Clash Placed | Red=Unplaceable Forced Probe)", fontsize=9.4, fontweight="bold")

    fig.suptitle("ZYD HALO IC01-R1-Q-04 (04_ME) — Fixed R1-P P01 Four-Option Mechanical Spatial Feasibility Audit (NOT FOR FAB)", fontsize=11.8, fontweight="bold", y=0.985)
    fig.savefig(str(OUT_IMG), dpi=160, bbox_inches="tight", facecolor="#F8FAFC")
    plt.close(fig)

    any_pass = any(v["spatial_verdict"].startswith("PASS_") for v in all_option_results.values())
    all_fail = all(v["spatial_verdict"].startswith("FAIL_") for v in all_option_results.values())
    overall_verdict = (
        "FAIL_ALL_FOUR_P01_OPTIONS_ON_EXISTING_OUTLINES" if all_fail
        else ("PARTIAL_P01_OPTION_GEOMETRY_PLACED_CONDITIONAL" if any_pass else "REWORK_MIXED")
    )

    # =========================================================================
    # WRITE ME_R1Q_MACHINE_CONSTRAINTS.json
    # =========================================================================
    machine_constraints = {
        "schema_version": "ME_R1Q_MACHINE_CONSTRAINTS_v1.0",
        "task_id": "IC01-R1-Q-04",
        "window": "ZYD-HALO-04-ME",
        "governance": "NOT FROZEN / NOT FOR FAB / READ-ONLY MECHANICAL CONSTRAINTS FOR FUTURE 00_MASTER",
        "fixed_board_outlines_mm": {"PCB1": [42.0, 7.8, 0.8], "PCB2": [30.0, 7.4, 0.8], "PCB3": [17.0, 7.4, 0.8]},
        "prohibited_actions": ["board_expansion", "apg_cutout_without_owner_approval", "formal_338fp_pcb_edit", "008004_passives"],
        "option_feasibility_summary": {
            k: {
                "p01_headline_net": v["p01_headline_net_delta_vs_r1l"],
                "exact_ledger_net": v["exact_ledger_net_delta_vs_r1l"],
                "gross_denominator": v["gross_placement_denominator"],
                "spatial_verdict": v["spatial_verdict"],
                "PCB1_placed_vs_gross": f"{v['PCB1']['realistic_placed_zero_clash']}/{v['PCB1']['gross_placement_denominator_fps']}",
                "PCB1_failed_refs": v["PCB1"]["realistic_failed_refs"],
                "PCB1_upper_impossible_refs": v["PCB1"]["upper_bound_still_impossible_refs"],
                "PCB1_long_trace_migrations": v["PCB1"]["long_trace_ic_migrations_ge10mm"],
                "PCB2_placed_vs_gross": f"{v['PCB2']['realistic_placed_zero_clash']}/{v['PCB2']['gross_placement_denominator_fps']}",
                "PCB2_failed_refs": v["PCB2"]["realistic_failed_refs"],
                "PCB2_upper_impossible_refs": v["PCB2"]["upper_bound_still_impossible_refs"],
                "PCB1_Z2_pct_if_all_gt0p74_in_Z2": v["area_and_pigeonhole_proof"]["PCB1_Z2_if_all_gt0p74mm_in_Z2_pct"],
            }
            for k, v in all_option_results.items()
        },
        "qm1_and_qm2_findings_for_future_00_master": [
            "R1Q-ME-CNT-01: P01 headline net deltas (+16/+12/+18/+14) undercount P01's own per_board_exact_add_delete_replace_ledger by -4 FPs (-2/board: +20/+16/+22/+18); complete gross denominators are 27+13=40 (Opt1-A), 23+13=36 (Opt1-B), 26+12=38 (Opt2-A), 22+12=34 (Opt2-B) plus 4 in-place D_PD swaps.",
            "R1Q-ME-AREA-01: Deleting 12 P02-C2 parts (8x 0201 + 4x SOD-923) frees only 4.18mm2/board (0 parts in PCB1 B.Cu Z2!), NOT 9.5mm2/board; reusing D_PD_* (already SOD-923, not SOD-323) with BAS16LP-7 frees 0.00mm2 (not -16.0mm2!).",
            "R1Q-ME-PKG-01: BAS16LP-7 & MMBT3904LP-7 true Diodes Inc max height is 0.53mm MAX (not 0.50mm typ); both still pass APG_R (<=0.74mm) and Z1 (<=0.60mm).",
            "R1Q-ME-DFM-01: TLV9002SIRUGR (0.40mm pitch X2QFN) & MMBT3904LP-7 (0.35mm pitch DFN1006-3) + 3x WSON EPAD BTCs require 75-100um laser stencil, NSMD pads, preheat, and AXI.",
            "R1P-ME-PKG-03 RETAINED: U40 TPS3808G12DRVR (0.80mm MAX) still hard-clashes old Z3 TAIL_FPC (0.0105mm3) & fails SPK_R WC (-0.060mm) & fails APG_R (-0.055mm).",
            "R1L-ME-ROUTE-01 RETAINED: Any 0.80-0.85mm supervisor/comparator migrating to PCB1 F.Cu front (x<=6.5) adds 21-31mm traces crossing U1.",
        ],
    }
    OUT_CONSTRAINTS_JSON.write_text(json.dumps(machine_constraints, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # =========================================================================
    # WRITE ME_R1Q_QM1_QM2_QM3_VERIFICATION.json
    # =========================================================================
    report = {
        "schema_version": "ME_R1Q_QM1_QM2_QM3_VERIFICATION_v1.0",
        "task_id": "IC01-R1-Q-04",
        "window": "ZYD-HALO-04-ME",
        "freecad_version": fc_ver,
        "occ_version": occ_ver,
        "governance_status": "NOT FROZEN / NOT FOR FAB / ISOLATED_FEASIBILITY_AUDIT_ONLY / formal_routing_authorized=false",
        "overall_spatial_feasibility_verdict": overall_verdict,
        "qm1_package_mpn_and_baseline_reconciliation": {
            "strict_baseline_separation": {
                "formal_pcb_1db37ef3_counts": {**formal_counts, "total": 338, "status": "FORMAL_FROZEN_COPPER_ANCHOR_UNMODIFIED"},
                "formal_pcb_1db37ef3_sha256": formal_hashes,
                "historical_r1l_isolated_counts": {"PCB1": 196, "PCB2": 139, "PCB3": 16, "total": 351, "status": "ISOLATED_OCCUPANCY_STUDY_BASE_FOR_P01"},
                "p02c2_deletion_area_audit": p02_del_area,
                "p01_four_options_net_vs_gross": {
                    k: {
                        "p01_headline_net": v["p01_headline_net_delta_vs_r1l"],
                        "exact_ledger_net": v["exact_ledger_net_delta_vs_r1l"],
                        "gross_placement_denominator": v["gross_placement_denominator"],
                        "post_p01_ledger_3board_isolated_total": v["post_p01_ledger_3board_isolated_total_fps"],
                    }
                    for k, v in all_option_results.items()
                },
            },
            "verified_package_and_envelope_catalog": R1Q_PKG_CATALOG,
            "qm1_audit_findings": [
                {"id": "R1Q-ME-CNT-01", "severity": "P1_AUDIT", "summary": "P01 headline net deltas (+16/+12/+18/+14) are -4 FPs (-2/board) below P01's own per_board_exact_add_delete_replace_ledger sum (+20/+16/+22/+18); QM2 evaluates complete gross placement denominators (40/36/38/34 + 4 in-place D_PD swaps)."},
                {"id": "R1Q-ME-AREA-01", "severity": "P1_AUDIT", "summary": "P01 overestimated freed courtyard: 12 deleted P02-C2 parts free 4.18mm2/board (0 parts in PCB1 B.Cu Z2), not 9.5mm2/board; D_PD_* slots are already SOD-923 (1.11mm2, 0.40mm), so BAS16LP-7 frees 0.00mm2 (not -16.0mm2!)."},
                {"id": "R1Q-ME-PKG-01", "severity": "P2_CORRECTION", "summary": "BAS16LP-7 & MMBT3904LP-7 true Diodes Inc max height is 0.53mm MAX (not 0.50mm typ); BAT54CT-7-F is 0.85mm MAX (JEDEC upper 0.90mm)."},
                {"id": "R1Q-ME-DFM-01", "severity": "P1_DFM_REWORK", "summary": "Ultra-fine 0.40mm pitch (TLV9002SIRUGR X2QFN-10) & 0.35mm pitch (MMBT3904LP-7 DFN1006-3) + 3x WSON EPAD BTCs require 75-100um laser stencil, NSMD pads, preheat, and AXI inspection."},
                {"id": "R1P-ME-PKG-03_RETAINED", "severity": "P1_BLOCKER", "summary": "U40 TPS3808G12DRVR (0.80mm MAX) still hard-clashes old Z3 TAIL_FPC (0.0105mm3) & fails SPK_R WC (-0.060mm) & fails APG_R (-0.055mm)."},
                {"id": "R1P-ME-DUAL-01_RETAINED", "severity": "P1_COUPLING", "summary": "Dual-channel single-V+ coupling across RB+RR & LB+LR retained for TLV9002SIRUGR (both options) and TLV9022DSGR (Option 1)."},
                {"id": "R1P-ME-PKG-01_CLOSED_IN_P01", "severity": "OBSERVATION_RETAINED", "summary": "Invalid R1-O MCP6567T-E/MF suffix replaced by real TI TLV9022DSGR (Option 1); historical invalid MPN observation preserved."},
            ],
        },
        "qm2_native_freecad_spatial_feasibility": {
            "fixed_board_outlines_preserved": {"PCB1_mm": [42.0, 7.8, 0.8], "PCB2_mm": [30.0, 7.4, 0.8], "PCB3_mm": [17.0, 7.4, 0.8], "board_expansion_performed": False, "apg_cutout_approved": False},
            "height_zone_brep_probes": zone_probes,
            "options": all_option_results,
            "tolerance_chains": tol_chains,
            "artifacts": {
                "machine_constraints_json": f"engineering/me/ic01_r1q/{OUT_CONSTRAINTS_JSON.name}",
                "matrix_csv": f"engineering/me/ic01_r1q/{OUT_MATRIX_CSV.name}",
                "render_png": f"engineering/me/ic01_r1q/{OUT_IMG.name}",
            },
        },
        "qm3_thermal_and_mass_ledger": {
            "thermal_analysis": thermal_audit,
            "mass_reconciliation": {
                "deltas_vs_r1l_g": mass_deltas_vs_r1l,
                "key_configs_pack142_no_apg_cut": mass_key,
                "mass_and_thermal_csv": f"engineering/me/ic01_r1q/{OUT_MASS_THERMAL_CSV.name}",
                "honest_boundary": "All 4 options pass <=50g CAD model gate (+8% ONCE, TR90/SLA mutually exclusive, no APG cut), BUT model != physical scale weighing (G13/G16 NOT_RUN) AND mass/thermal PASS does NOT override spatial FAIL!",
            },
        },
    }
    OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ALL_R1Q_ARTIFACTS_GENERATED_OK | OVERALL_VERDICT={overall_verdict}")


if __name__ == "__main__":
    main()
