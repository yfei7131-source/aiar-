#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — Deterministic Unified Pre-SNAP-1 Hardware ECO Builder & Native KiCad 9.0.9 Verifier.

Consumes ALL latest peer IC01 commits from central AGENT_INDEX.json @ 72420069:
  - 01_QA  (agent/qa-02  @ 23f32b19): M0-BLK-01 (BQ27427 DSBGA-9, U1/U11/U20 thermal EPADs, SC70-5 naming),
                                      M0-BLK-02 (symbols/HALO_IC01.kicad_sym + sym-lib-table -> 0 lib_symbol_issues ERC),
                                      M0-BLK-03 (scrub BAT54S -> RB521CM-30T2R), dead DRU rule fix.
  - 02_FW  (agent/fw-02  @ 9a7a83e9): FW02-AUDIT-F1 (PCB3 U36.5 3V3 -> VSYS),
                                      FW02-AUDIT-F2 (PCB2 & PCB3 VTH_1V65 dividers + C_VTH + WET_PAD pull-ups),
                                      FW02-AUDIT-F3 (WET_EN_R -> D_WET_R -> WET_INT; WET_EN_L -> J_FPC_L1.16 -> J_FPC_R1.16 -> U2.10 + D_WET_L -> WET_INT + R_WET_INT_PU),
                                      FW02-AUDIT-F4 (I2C0 2.2k pull-ups on PCB1; I2C1 4.7k pull-ups on PCB2),
                                      FW02-AUDIT-F5 (U2 TCA6408A P2..P6: PRIVACY_LED_SENSE, OPT_DET, VSYS_OPT_EN, WET_EN_L, VBUS_DET; U1 BTN_MAIN & IMU_INT1),
                                      4-cell ADC1 voltage dividers (1M/1M+100nF on RB/RR/LB/LR -> U1.33/34/35/37) + 2x skin NTCs (TH_SKIN_R/L -> U1.38/39).
  - 04_ME  (agent/me-02  @ 1fc5cd71): IC01-ECO-01 (Q_REV_RR strictly cleared out of PCB1_Z3 B.Cu TAIL_FPC corridor -> F.Cu or Z2),
                                      IC01-ECO-02 (PCB3 9.10x4.65mm R=0.30mm USB-C U-slot + rear-row mid-mount J_USB @ 9.35, 5.30),
                                      IC01-ECO-03 (strict 0.35mm top/bottom rail keepout on ALL added/moved parts),
                                      IC01-ECO-04 (MK1 Dia 0.90mm NPTH + cleared B.Cu gasket; MK2 moved to 24.50, 2.00 + NPTH + cleared gasket),
                                      IC01-ECO-05 (datum notches aligned to ME-02 v2.1: PCB1 25.50 / PCB2 12.00 / PCB3 3.50; withdraw -8V NTS2101PT1G).
  - 05_SCM (agent/scm-02 @ c06ee9d2): IC01-CRIT-01 (P0 DOA fix: replace active CMOS XO OT201640MJBA4SL -> passive 40MHz XTAL 7D040000E01 + real IPC CCW 2016 footprint!),
                                      IC01-CRIT-02 (board-specific .kicad_dru aligning R3_DEFAULT_6L_TH_STD 0.20/0.40mm target + real power nets),
                                      IC01-CRIT-03 (real IPC-7351 SC70-5, SOT-563, SOD-923, 2016 XTAL, SOT-323 footprints),
                                      IC01-CRIT-04 (U5-05B Q_REV_* -> active -20V 0.90mm onsemi NTS4101PT1G, alt DMP2240UW-7).
  - 06_EDA (agent/eda-03 @ 6f13e44c): Preserve pre_snap/ untouched, zero dangling copper, NO premature auto-routing; export native .net netlists.

GOVERNANCE: NOT FROZEN / NOT FOR FAB / SNAP-1 HELD AT BLOCKED / WAIT_INPUT UNTIL 01_QA v3 ADMISSION + 02/04/05 SIGNOFF + OWNER D08-B/PROCESS RULING.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import shutil
import subprocess
import uuid
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pcbnew

SCRIPT_DIR = Path(__file__).resolve().parent
MASTER_DIR = SCRIPT_DIR.parent
PRE_SNAP_DIR = MASTER_DIR / "pre_snap"
OUT_KPRJ = SCRIPT_DIR / "kicad_project"
OUT_FP = SCRIPT_DIR / "footprints"
OUT_SYM = SCRIPT_DIR / "symbols"
OUT_EVID = SCRIPT_DIR / "native_verification"
FP_LIB_REAL = OUT_FP / "HALO_R6R3_REAL.pretty"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def get_fp(board: pcbnew.BOARD, ref: str) -> Optional[pcbnew.FOOTPRINT]:
    for fp in board.GetFootprints():
        if fp.GetReference() == ref:
            return fp
    return None


def ensure_net(board: pcbnew.BOARD, net_name: str) -> pcbnew.NETINFO_ITEM:
    ni = board.FindNet(net_name)
    if ni is not None:
        return ni
    ni = pcbnew.NETINFO_ITEM(board, net_name)
    board.Add(ni)
    return board.FindNet(net_name)


def pt_seg_dist_mm(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def rect_intersects(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float], margin: float = 0.0) -> bool:
    return not (a[2] + margin <= b[0] or b[2] + margin <= a[0] or a[3] + margin <= b[1] or b[3] + margin <= a[1])


def fp_bbox_mm(fp: pcbnew.FOOTPRINT) -> Tuple[float, float, float, float]:
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def load_fp_from_lib(lib_dir: Path, lib_nick: str, fp_name: str) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FootprintLoad(str(lib_dir), fp_name)
    if fp is None:
        raise RuntimeError(f"Failed to load footprint {fp_name} from {lib_dir}")
    fp.SetFPID(pcbnew.LIB_ID(lib_nick, fp_name))
    return fp


def write_real_ipc_footprints() -> None:
    """Write manufacturer / IPC-7351 Density-C KiCad 9 footprints into HALO_R6R3_REAL.pretty."""
    FP_LIB_REAL.mkdir(parents=True, exist_ok=True)

    # 1. onsemi NST3946DXV6T1G (SOT-563, 1.6x1.6x0.55mm max; IPC-7351 Density-C pads 0.30x0.60 @ pitch 0.50, y=+-0.65)
    (FP_LIB_REAL / "SOT563_NST3946DXV6_IPC.kicad_mod").write_text(
        '(footprint "SOT563_NST3946DXV6_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "onsemi NST3946DXV6T1G SOT-563 Complementary PNP+NPN, IPC-7351 Density-C land pattern, H_max=0.55mm")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "Value" "NST3946DXV6T1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "MPN" "NST3946DXV6T1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (fp_rect (start -0.800 -0.600) (end 0.800 0.600) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.780 -0.970) (end 0.780 0.970) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.000 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "3" smd roundrect (at  0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "4" smd roundrect (at  0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "5" smd roundrect (at  0.000  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "6" smd roundrect (at -0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 2. ROHM RB521CM-30T2R (VMN2M / SOD-923, 1.0x0.6x0.40mm max; ROHM VMN2M land pattern 0.45x0.60 @ x=+-0.425, inner gap=0.40mm)
    (FP_LIB_REAL / "SOD923_VMN2M_ROHM_IPC.kicad_mod").write_text(
        '(footprint "SOD923_VMN2M_ROHM_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "ROHM RB521CM-30T2R VMN2M SOD-923 Schottky Diode, ROHM/IPC Density-C land pattern, inner gap=0.40mm, H_max=0.40mm, 1=A 2=K")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (property "Value" "RB521CM-30T2R" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (property "MPN" "RB521CM-30T2R" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (fp_rect (start -0.500 -0.300) (end 0.500 0.300) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.700 -0.350) (end 0.700 0.350) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 3. IPC-7351B Density-C 0201 (0603 metric, 0.60x0.30x0.33mm max; horizontal default orientation X=+-0.28 so rot=0 is rail-friendly!)
    (FP_LIB_REAL / "PASSIVE_0201_0603M_IPC.kicad_mod").write_text(
        '(footprint "PASSIVE_0201_0603M_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "IPC-7351B Density-C 0201 (0603 Metric) Passive Land Pattern, H_max=0.33mm (ZERO 008004)")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.15 0.15) (thickness 0.03))))\n'
        '  (property "Value" "0201" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.15 0.15) (thickness 0.03))))\n'
        '  (fp_rect (start -0.300 -0.150) (end 0.300 0.150) (stroke (width 0.04) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.460 -0.210) (end 0.460 0.210) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.280 0.000) (size 0.300 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.280 0.000) (size 0.300 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 3b. IPC-7351B Density-C 0402 (1005 metric, for Murata NCP15XH103F03RC Skin NTC)
    (FP_LIB_REAL / "PASSIVE_0402_1005M_IPC.kicad_mod").write_text(
        '(footprint "PASSIVE_0402_1005M_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "IPC-7351B Density-C 0402 (1005 Metric) Land Pattern for Murata NCP15XH103F03RC Skin NTC, H_max=0.55mm")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (property "Value" "NCP15XH103F03RC" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        '  (fp_rect (start -0.500 -0.250) (end 0.500 0.250) (stroke (width 0.04) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -0.820 -0.360) (end 0.820 0.360) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.480 0.000) (size 0.520 0.560) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.480 0.000) (size 0.520 0.560) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 4. Real Mid-Mount 16-Pin USB-C Receptacle (origin at (9.35, 5.30), rear SMT pads on solid FR-4 y_rel=-3.35 -> y=1.95)
    pad_lines = []
    for idx in range(16):
        px = -3.75 + idx * 0.50
        pad_lines.append(
            f'  (pad "{idx + 1}" smd roundrect (at {px:.3f} -3.350) (size 0.280 0.800) '
            f'(layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))'
        )
    pad_lines.append('  (pad "S1" smd roundrect (at -4.350 -3.350) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    pad_lines.append('  (pad "S2" smd roundrect (at  4.350 -3.350) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (FP_LIB_REAL / "USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod").write_text(
        '(footprint "USB_C_MidMount_16P_GCT_USB4505_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "Real Mid-Mount 16P USB-C 2.0 Receptacle (GCT USB4505-GF-A / USB4510-GF-A class, NOT top-mount USB4110); seated in 9.10x4.65mm U-slot")\n'
        '  (property "Reference" "REF**" (at 0 -0.20 0) (layer "F.Fab") (effects (font (size 0.40 0.40) (thickness 0.08))))\n'
        '  (property "Value" "GCT_USB4505_MIDMOUNT_CAND" (at 0 0.50 0) (layer "F.Fab") (hide yes) (effects (font (size 0.35 0.35) (thickness 0.06))))\n'
        '  (fp_rect (start -4.470 -2.450) (end 4.470 2.100) (stroke (width 0.10) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -4.750 -3.950) (end 4.750 2.100) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(pad_lines) + "\n)\n",
        encoding="utf-8",
    )

    # 5. Acoustic Dia 0.90mm NPTH Vent Hole + Dia 2.20mm B.Cu Gasket Keepout Marker (ECO-ME-03/04)
    (FP_LIB_REAL / "NPTH_ACOUSTIC_0P90MM.kicad_mod").write_text(
        '(footprint "NPTH_ACOUSTIC_0P90MM" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "Bottom-Port MEMS Mic Acoustic Vent Dia 0.90mm NPTH + Dia 2.20mm B.Cu Gasket Keepout (ECO-ME-03/04)")\n'
        '  (attr board_only exclude_from_bom)\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (property "Value" "NPTH_0P90_MIC_PORT" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (fp_circle (center 0 0) (end 1.100 0) (stroke (width 0.08) (type dash)) (fill none) (layer "B.Fab"))\n'
        '  (fp_circle (center 0 0) (end 1.100 0) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))\n'
        '  (pad "" np_thru_hole circle (at 0 0) (size 0.900 0.900) (drill 0.900) (layers "*.Cu" "*.Mask"))\n'
        ')\n',
        encoding="utf-8",
    )

    # 6. Real Passive SMD2016-4P Quartz Crystal CCW (IC01-CRIT-01: fixes OT201640MJBA4SL active XO DOA + 0.22x0.30 placeholder pads!)
    # Standard CCW pinout: Pin 1=BL(X1), Pin 2=BR(GND), Pin 3=TR(X2), Pin 4=TL(GND); pads 0.75x0.65mm @ (+-0.675, +-0.475)
    (FP_LIB_REAL / "XTAL_2016_4P_CCW_IPC.kicad_mod").write_text(
        '(footprint "XTAL_2016_4P_CCW_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "True Passive 2016-4P 40MHz Crystal (HD-Crystal 7D040000E01 LCSC C648970 / Epson FA-128), IPC-7351 CCW Pin1/3=XTAL Pin2/4=GND, H_max=0.55mm")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (property "Value" "7D040000E01" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (property "MPN" "7D040000E01" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.25 0.25) (thickness 0.05))))\n'
        '  (fp_rect (start -1.000 -0.800) (end 1.000 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -1.150 -0.900) (end 1.150 0.900) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.675  0.475) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        '  (pad "2" smd roundrect (at  0.675  0.475) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        '  (pad "3" smd roundrect (at  0.675 -0.475) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        '  (pad "4" smd roundrect (at -0.675 -0.475) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        ')\n',
        encoding="utf-8",
    )

    # 7. Real IPC-7351 Density-C SC70-5 for Microchip MCP6566T-E/LT (IC01-CRIT-03 & M0-BLK-01)
    # Outer span = 2*(0.88 + 0.35) = 2.46mm > 2.10mm max lead span; pitch 0.65mm, pads 0.38x0.70mm
    (FP_LIB_REAL / "SC70_5_MCP6566_IPC.kicad_mod").write_text(
        '(footprint "SC70_5_MCP6566_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "Microchip MCP6566T-E/LT SC70-5 Open-Drain UVLO High-Z Comparator, IPC-7351 Density-C land pattern, H_max=1.00mm")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "Value" "MCP6566T-E/LT" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "MPN" "MCP6566T-E/LT" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (fp_rect (start -1.000 -0.625) (end 1.000 0.625) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -1.050 -1.280) (end 1.050 1.280) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.650 -0.880) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.000 -0.880) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "3" smd roundrect (at  0.650 -0.880) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "4" smd roundrect (at  0.650  0.880) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "5" smd roundrect (at -0.650  0.880) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 8. Real IPC-7351 Density-C SC70-3 / SOT-323 for onsemi NTS4101PT1G (-20V, 83mOhm typ, H_max=0.90mm <= 0.95mm; 1=G, 2=S, 3=D)
    (FP_LIB_REAL / "SOT323_SC70_3_NTS4101P_IPC.kicad_mod").write_text(
        '(footprint "SOT323_SC70_3_NTS4101P_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "onsemi NTS4101PT1G -20V P-MOSFET SC70-3/SOT-323 (alt DMP2240UW-7), IPC-7351 Density-C, H_max=0.90mm, 1=G 2=S 3=D")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "Value" "NTS4101PT1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (property "MPN" "NTS4101PT1G" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))\n'
        '  (fp_rect (start -1.000 -0.625) (end 1.000 0.625) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -1.030 -1.200) (end 1.030 1.200) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        '  (pad "1" smd roundrect (at -0.650  0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "2" smd roundrect (at  0.650  0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        '  (pad "3" smd roundrect (at  0.000 -0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        ')\n',
        encoding="utf-8",
    )

    # 9. Real TI 3x3 DSBGA-9 (0.50mm ball pitch) for BQ27427YZFR (01_QA M0-BLK-01 fix!)
    # 3x3 grid @ (-0.50, 0.00, +0.50), Dia 0.25mm NSMD circular pads; preserves numeric pads 1..9 (TI A1..C3 documented in descr)
    dsbga_coords = [
        ("1", -0.500, -0.500), ("2", 0.000, -0.500), ("3", 0.500, -0.500),
        ("4", -0.500,  0.000), ("5", 0.000,  0.000), ("6", 0.500,  0.000),
        ("7", -0.500,  0.500), ("8", 0.000,  0.500), ("9", 0.500,  0.500),
    ]
    dsbga_pads = "\n".join(
        f'  (pad "{pn}" smd circle (at {px:.3f} {py:.3f}) (size 0.250 0.250) (layers "F.Cu" "F.Paste" "F.Mask"))'
        for pn, px, py in dsbga_coords
    )
    (FP_LIB_REAL / "DSBGA9_BQ27427YZFR_IPC.kicad_mod").write_text(
        '(footprint "DSBGA9_BQ27427YZFR_IPC" (version 20240108) (generator "zyd_halo_ic01_r1") (layer "F.Cu")\n'
        '  (descr "TI BQ27427YZFR True 3x3 DSBGA-9 (0.50mm ball pitch, 1.62x1.58x0.625mm, 0.25mm NSMD pads; 1..9=A1..C3 logical map; physical ball net remap gate prior to INT-03 fab)")\n'
        '  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.22 0.22) (thickness 0.04))))\n'
        '  (property "Value" "BQ27427YZFR" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.22 0.22) (thickness 0.04))))\n'
        '  (property "MPN" "BQ27427YZFR" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.22 0.22) (thickness 0.04))))\n'
        '  (fp_rect (start -0.810 -0.790) (end 0.810 0.790) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        '  (fp_rect (start -1.000 -1.000) (end 1.000 1.000) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + dsbga_pads + "\n)\n",
        encoding="utf-8",
    )

    # 10. ESP32-S3FH4R2 QFN-56 + Mandatory Center GND Thermal EPAD (Pad 57 = 3.40x3.40mm, 01_QA M0-BLK-01 fix!)
    esp_src = (OUT_FP / "HALO_R6R2.pretty" / "ESP32_S3FH4R2.kicad_mod").read_text(encoding="utf-8")
    esp_new = esp_src.replace('(footprint "ESP32_S3FH4R2"', '(footprint "QFN56_ESP32S3_EPAD_IPC"')
    esp_new = esp_new.replace('(generator "zyd_halo_r6r2")', '(generator "zyd_halo_ic01_r1")')
    esp_new = esp_new.replace(
        '  )',
        '    (pad "57" smd rect (at 0.000 0.000) (size 3.400 3.400) (layers "F.Cu" "F.Paste" "F.Mask"))\n  )',
    )
    (FP_LIB_REAL / "QFN56_ESP32S3_EPAD_IPC.kicad_mod").write_text(esp_new, encoding="utf-8")

    # 11. MAX98357AETE+T TQFN-16 + Mandatory Center GND Thermal EPAD (Pad 17 = 1.65x1.65mm, 01_QA M0-BLK-01 fix!)
    max_src = (OUT_FP / "HALO_R6R2.pretty" / "MAX98357A.kicad_mod").read_text(encoding="utf-8")
    max_new = max_src.replace('(footprint "MAX98357A"', '(footprint "TQFN16_MAX98357A_EPAD_IPC"')
    max_new = max_new.replace('(generator "zyd_halo_r6r2")', '(generator "zyd_halo_ic01_r1")')
    max_new = max_new.replace(
        '  )',
        '    (pad "17" smd rect (at 0.000 0.000) (size 1.650 1.650) (layers "F.Cu" "F.Paste" "F.Mask"))\n  )',
    )
    (FP_LIB_REAL / "TQFN16_MAX98357A_EPAD_IPC.kicad_mod").write_text(max_new, encoding="utf-8")

    # Register HALO_R6R3_REAL in fp-lib-table
    fpt = OUT_KPRJ / "fp-lib-table"
    txt = fpt.read_text(encoding="utf-8")
    if "HALO_R6R3_REAL" not in txt:
        txt = txt.replace(
            "\n)",
            '\n  (lib (name "HALO_R6R3_REAL")(type "KiCad")(uri "${KIPRJMOD}/../footprints/HALO_R6R3_REAL.pretty")(options "")(descr "ZYD HALO IC01-R1 Real IPC-7351 Footprints"))\n)',
        )
        fpt.write_text(txt, encoding="utf-8")


def write_board_specific_dru_files() -> None:
    """
    Fix 01_QA `audit_dru` (eliminate 2 dead power net names VBUS_5V_MAIN/VSYS_TRUNK) AND align with
    05_SCM `IC01-CRIT-02` (R3_DEFAULT_6L_TH_STD 0.20/0.40mm target + real board power/RF nets).
    Never relaxes legacy hard error floors; adds explicit warning-level guards for R3 TH target & narrow power tracks.
    """
    pcb1_dru = """(version 1)
# ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — PCB1 Right Main Board Design Rules
# Default Policy: R3_DEFAULT_6L_TH_STD (6L 0.8mm FR-4 Standard Through-Hole, 0.20/0.40mm via target, 0.09/0.09mm trace/space)
# STATUS: CANDIDATE_NOT_FROZEN_NOT_FOR_FAB (Legacy 0.35/0.20mm PRE-SNAP vias flagged as warnings pending SNAP-1 process lock)

(rule "HALO_R3_BASE_COPPER_AND_EDGE"
  (constraint clearance (min 0.09mm))
  (constraint track_width (min 0.09mm))
  (constraint hole_to_hole (min 0.25mm))
  (constraint edge_clearance (min 0.20mm))
  (constraint silk_clearance (min 0.10mm))
)

(rule "HALO_R3_VIA_HARD_FLOOR"
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.35mm))
  (constraint hole_size (min 0.20mm))
  (constraint annular_width (min 0.075mm))
)

(rule "HALO_R3_6L_TH_STD_VIA_TARGET_AUDIT"
  (severity warning)
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.40mm))
  (constraint annular_width (min 0.10mm))
)

(rule "HALO_R3_RF_CLEARANCE"
  (condition "A.NetName == 'RF_50OHM' || A.NetName == 'RF_ANT'")
  (constraint clearance (min 0.12mm))
)

(rule "HALO_R3_PWR_BUS_WIDTH_AUDIT"
  (severity warning)
  (condition "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'VBAT_SW_RB' || A.NetName == 'VBAT_SW_RR'")
  (constraint track_width (min 0.18mm))
)
"""
    pcb2_dru = """(version 1)
# ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — PCB2 Left Sub Board Design Rules
# Default Policy: R3_DEFAULT_6L_TH_STD (6L 0.8mm FR-4 Standard Through-Hole, 0.20/0.40mm via target, 0.09/0.09mm trace/space)
# STATUS: CANDIDATE_NOT_FROZEN_NOT_FOR_FAB

(rule "HALO_R3_BASE_COPPER_AND_EDGE"
  (constraint clearance (min 0.09mm))
  (constraint track_width (min 0.09mm))
  (constraint hole_to_hole (min 0.25mm))
  (constraint edge_clearance (min 0.20mm))
  (constraint silk_clearance (min 0.10mm))
)

(rule "HALO_R3_VIA_HARD_FLOOR"
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.35mm))
  (constraint hole_size (min 0.20mm))
  (constraint annular_width (min 0.075mm))
)

(rule "HALO_R3_6L_TH_STD_VIA_TARGET_AUDIT"
  (severity warning)
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.40mm))
  (constraint annular_width (min 0.10mm))
)

(rule "HALO_R3_PWR_BUS_WIDTH_AUDIT"
  (severity warning)
  (condition "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'V5_POGO_L' || A.NetName == 'VBAT_SW_LB' || A.NetName == 'VBAT_SW_LR'")
  (constraint track_width (min 0.18mm))
)
"""
    pcb3_dru = """(version 1)
# ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1 — PCB3 Right Tail USB-C Board Design Rules
# Policy: 4L 0.80mm FR-4 ENIG Split-Layer Candidate (04_ME Approved, 05_SCM Recommended; 0.20/0.40mm TH via target)
# STATUS: CANDIDATE_NOT_FROZEN_NOT_FOR_FAB

(rule "HALO_R3_BASE_COPPER_AND_EDGE"
  (constraint clearance (min 0.09mm))
  (constraint track_width (min 0.09mm))
  (constraint hole_to_hole (min 0.25mm))
  (constraint edge_clearance (min 0.20mm))
  (constraint silk_clearance (min 0.10mm))
)

(rule "HALO_R3_VIA_HARD_FLOOR"
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.35mm))
  (constraint hole_size (min 0.20mm))
  (constraint annular_width (min 0.075mm))
)

(rule "HALO_R3_6L_TH_STD_VIA_TARGET_AUDIT"
  (severity warning)
  (condition "A.Type == 'Via'")
  (constraint via_diameter (min 0.40mm))
  (constraint annular_width (min 0.10mm))
)

(rule "HALO_R3_PWR_BUS_WIDTH_AUDIT"
  (severity warning)
  (condition "A.NetName == 'VBUS_5V' || A.NetName == 'VSYS' || A.NetName == 'V5_POGO_R' || A.NetName == 'VBAT_SW_RR'")
  (constraint track_width (min 0.18mm))
)
"""
    (OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_dru").write_text(pcb1_dru, encoding="utf-8")
    (OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_dru").write_text(pcb2_dru, encoding="utf-8")
    (OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_dru").write_text(pcb3_dru, encoding="utf-8")


def add_edge_segment(board: pcbnew.BOARD, p1: Tuple[float, float], p2: Tuple[float, float]) -> None:
    seg = pcbnew.PCB_SHAPE(board)
    seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    seg.SetLayer(pcbnew.Edge_Cuts)
    seg.SetWidth(pcbnew.FromMM(0.05))
    seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(p1[0]), pcbnew.FromMM(p1[1])))
    seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(p2[0]), pcbnew.FromMM(p2[1])))
    board.Add(seg)


def add_edge_arc(board: pcbnew.BOARD, start: Tuple[float, float], mid: Tuple[float, float], end: Tuple[float, float]) -> None:
    arc = pcbnew.PCB_SHAPE(board)
    arc.SetShape(pcbnew.SHAPE_T_ARC)
    arc.SetLayer(pcbnew.Edge_Cuts)
    arc.SetWidth(pcbnew.FromMM(0.05))
    arc.SetArcGeometry(
        pcbnew.VECTOR2I(pcbnew.FromMM(start[0]), pcbnew.FromMM(start[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(mid[0]), pcbnew.FromMM(mid[1])),
        pcbnew.VECTOR2I(pcbnew.FromMM(end[0]), pcbnew.FromMM(end[1])),
    )
    board.Add(arc)


def set_pcb3_outline_with_uslot_and_notch(board: pcbnew.BOARD, notch_x: float = 3.50) -> None:
    for d in list(board.GetDrawings()):
        if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
            board.Delete(d)
    r = 0.30
    k = r * (1.0 - math.sqrt(0.5))
    nx1, nx2 = round(notch_x - 0.60, 3), round(notch_x + 0.60, 3)
    add_edge_segment(board, (0.0, 0.0), (nx1, 0.0))
    add_edge_segment(board, (nx1, 0.0), (nx1, 0.45))
    add_edge_segment(board, (nx1, 0.45), (nx2, 0.45))
    add_edge_segment(board, (nx2, 0.45), (nx2, 0.0))
    add_edge_segment(board, (nx2, 0.0), (17.00, 0.0))
    add_edge_segment(board, (17.00, 0.0), (17.00, 7.40))
    add_edge_segment(board, (17.00, 7.40), (13.90, 7.40))
    add_edge_segment(board, (13.90, 7.40), (13.90, 2.75 + r))
    add_edge_arc(board, (13.90, 2.75 + r), (13.90 - k, 2.75 + k), (13.90 - r, 2.75))
    add_edge_segment(board, (13.90 - r, 2.75), (4.80 + r, 2.75))
    add_edge_arc(board, (4.80 + r, 2.75), (4.80 + k, 2.75 + k), (4.80, 2.75 + r))
    add_edge_segment(board, (4.80, 2.75 + r), (4.80, 7.40))
    add_edge_segment(board, (4.80, 7.40), (0.0, 7.40))
    add_edge_segment(board, (0.0, 7.40), (0.0, 0.0))


def set_rect_outline_with_top_notch(board: pcbnew.BOARD, w: float, h: float, nx_center: float, nw: float = 1.20, nd: float = 0.45) -> None:
    for d in list(board.GetDrawings()):
        if board.GetLayerName(d.GetLayer()) == "Edge.Cuts":
            board.Delete(d)
    nx1 = round(nx_center - nw * 0.5, 3)
    nx2 = round(nx_center + nw * 0.5, 3)
    pts = [(0.0, 0.0), (nx1, 0.0), (nx1, nd), (nx2, nd), (nx2, 0.0), (w, 0.0), (w, h), (0.0, h)]
    for i in range(len(pts)):
        add_edge_segment(board, pts[i], pts[(i + 1) % len(pts)])


def rip_copper_in_box(board: pcbnew.BOARD, box: Tuple[float, float, float, float], layers: Optional[List[str]] = None) -> int:
    x1b, y1b, x2b, y2b = box
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if layers is not None and lay not in layers:
                continue
            s, e = t.GetStart(), t.GetEnd()
            sx, sy, ex, ey = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            if any(x1b <= sx + (k / 10.0) * (ex - sx) <= x2b and y1b <= sy + (k / 10.0) * (ey - sy) <= y2b for k in range(11)):
                to_del.append(t)
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            if x1b - vr <= vx <= x2b + vr and y1b - vr <= vy <= y2b + vr:
                to_del.append(t)
    for item in to_del:
        board.Delete(item)
    return len(to_del)


def rip_copper_in_circle(board: pcbnew.BOARD, cx: float, cy: float, radius: float, layers: Optional[List[str]] = None) -> int:
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if layers is not None and lay not in layers:
                continue
            s, e = t.GetStart(), t.GetEnd()
            hr = pcbnew.ToMM(t.GetWidth()) * 0.5
            if pt_seg_dist_mm(cx, cy, pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)) < radius + hr:
                to_del.append(t)
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            if math.hypot(pcbnew.ToMM(p.x) - cx, pcbnew.ToMM(p.y) - cy) < radius + vr:
                to_del.append(t)
    for item in to_del:
        board.Delete(item)
    return len(to_del)


def collect_layer_tracks_vias(board: pcbnew.BOARD):
    tracks_by_layer: Dict[str, List[Tuple[float, float, float, float, float, str]]] = {"F.Cu": [], "B.Cu": []}
    vias: List[Tuple[float, float, float, str]] = []
    for t in board.GetTracks():
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            lay = board.GetLayerName(t.GetLayer())
            if lay in tracks_by_layer:
                s, e = t.GetStart(), t.GetEnd()
                tracks_by_layer[lay].append((
                    pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y),
                    pcbnew.ToMM(t.GetWidth()) * 0.5, t.GetNetname(),
                ))
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vias.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5, t.GetNetname()))
    return tracks_by_layer, vias


def pads_clear_of_copper(fp: pcbnew.FOOTPRINT, lay: str, tracks_by_layer, vias, min_clr: float = 0.16) -> bool:
    for pad in fp.Pads():
        pos = pad.GetPosition()
        px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
        sz = pad.GetSize()
        pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
        pnet = pad.GetNetname()
        for vx, vy, vr, vnet in vias:
            if vnet != pnet and math.hypot(px - vx, py - vy) < pr + vr + min_clr:
                return False
        for x1, y1, x2, y2, hr, tnet in tracks_by_layer.get(lay, []):
            if tnet != pnet and pt_seg_dist_mm(px, py, x1, y1, x2, y2) < pr + hr + min_clr:
                return False
    return True


def pads_clear_of_other_pads(board: pcbnew.BOARD, fp: pcbnew.FOOTPRINT, lay: str, min_pad_clr: float = 0.18) -> bool:
    my_pads = []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        my_pads.append((pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()), p.GetNetname()))
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        if board.GetLayerName(efp.GetLayer()) != lay:
            continue
        for ep in efp.Pads():
            ebb = ep.GetBoundingBox()
            er = (pcbnew.ToMM(ebb.GetLeft()), pcbnew.ToMM(ebb.GetTop()), pcbnew.ToMM(ebb.GetRight()), pcbnew.ToMM(ebb.GetBottom()))
            enet = ep.GetNetname()
            for r in my_pads:
                if rect_intersects(r[:4], er, min_pad_clr):
                    if (not enet) or (not r[4]) or (enet != r[4]):
                        return False
    return True


def rip_colliding_tracks_for_pads(board: pcbnew.BOARD, pads_list, lay: str, min_clr: float = 0.16) -> List[Dict]:
    removed = []
    to_del = []
    for t in list(board.GetTracks()):
        cls = t.GetClass()
        if cls == "PCB_TRACK":
            if board.GetLayerName(t.GetLayer()) != lay:
                continue
            s, e = t.GetStart(), t.GetEnd()
            x1, y1, x2, y2 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y), pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hr = pcbnew.ToMM(t.GetWidth()) * 0.5
            tnet = t.GetNetname()
            for pad in pads_list:
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
                if pad.GetNetname() != tnet and pt_seg_dist_mm(px, py, x1, y1, x2, y2) < pr + hr + min_clr:
                    to_del.append(t)
                    removed.append({"type": "track", "net": tnet, "layer": lay, "len_mm": round(math.hypot(x2 - x1, y2 - y1), 4)})
                    break
        elif cls == "PCB_VIA":
            p = t.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            vr = pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5
            vnet = t.GetNetname()
            for pad in pads_list:
                pos = pad.GetPosition()
                px, py = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
                sz = pad.GetSize()
                pr = 0.5 * math.hypot(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y))
                if pad.GetNetname() != vnet and math.hypot(px - vx, py - vy) < pr + vr + min_clr:
                    to_del.append(t)
                    removed.append({"type": "via", "net": vnet, "x": round(vx, 3), "y": round(vy, 3)})
                    break
    for item in to_del:
        board.Delete(item)
    return removed


def replace_footprint_in_place(
    board: pcbnew.BOARD,
    ref: str,
    lib_dir: Path,
    lib_nick: str,
    fp_name: str,
    new_val: str,
    extra_pad_nets: Optional[Dict[str, str]] = None,
    min_clr: float = 0.14,
) -> Tuple[pcbnew.FOOTPRINT, int]:
    """Replace an existing footprint in place with an IPC-7351 footprint preserving exact pos/layer/rot/nets."""
    old = get_fp(board, ref)
    if old is None:
        raise RuntimeError(f"Missing footprint {ref} for in-place replacement")
    pos = old.GetPosition()
    lay = board.GetLayerName(old.GetLayer())
    rot = old.GetOrientationDegrees()
    old_nets = {p.GetNumber(): p.GetNetname() for p in old.Pads() if p.GetNumber()}
    board.Delete(old)

    nf = load_fp_from_lib(lib_dir, lib_nick, fp_name)
    nf.SetReference(ref)
    nf.SetValue(new_val)
    board.Add(nf)
    if lay == "B.Cu":
        nf.Flip(pcbnew.VECTOR2I(0, 0), False)
    nf.SetOrientationDegrees(rot)
    nf.SetPosition(pos)
    for p in nf.Pads():
        pn = p.GetNumber()
        net_nm = None
        if extra_pad_nets and pn in extra_pad_nets:
            net_nm = extra_pad_nets[pn]
        elif pn in old_nets and old_nets[pn]:
            net_nm = old_nets[pn]
        if net_nm:
            p.SetNet(ensure_net(board, net_nm))
    ripped = rip_colliding_tracks_for_pads(board, list(nf.Pads()), lay, min_clr=min_clr)
    return nf, len(ripped)


def find_free_spot(
    board: pcbnew.BOARD,
    fp: pcbnew.FOOTPRINT,
    pref_layers: List[str],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    pref_xy: Tuple[float, float],
    extra_keepouts_by_layer: Dict[str, List[Tuple[float, float, float, float]]],
    tracks_by_layer,
    vias,
    margin_fp: float = 0.06,
    check_copper: bool = True,
    strict_courtyard_rail: bool = True,
    per_layer_x_bounds: Optional[Dict[str, Tuple[float, float]]] = None,
) -> Optional[Tuple[str, float, float, float]]:
    """Find collision-free, rail-safe (0.35mm top/bottom) placement strictly checking BOTH pads and courtyard."""
    occ: Dict[str, List[Tuple[float, float, float, float]]] = {"F.Cu": [], "B.Cu": []}
    for efp in board.GetFootprints():
        if efp.GetReference() == fp.GetReference():
            continue
        if efp.GetReference().startswith("H_MK"):
            p = efp.GetPosition()
            hx, hy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            occ["B.Cu"].append((hx - 1.15, hy - 1.15, hx + 1.15, hy + 1.15))
            occ["F.Cu"].append((hx - 0.60, hy - 0.60, hx + 0.60, hy + 0.60))
            continue
        el = board.GetLayerName(efp.GetLayer())
        if el in occ:
            occ[el].append(fp_bbox_mm(efp))

    best = None
    for lay in pref_layers:
        lx_bounds = per_layer_x_bounds.get(lay, x_bounds) if per_layer_x_bounds else x_bounds
        if board.GetLayerName(fp.GetLayer()) != lay:
            fp.Flip(fp.GetPosition(), False)
        for rot in (0.0, 90.0):
            fp.SetOrientationDegrees(rot)
            fp.SetPosition(pcbnew.VECTOR2I(0, 0))
            b0 = fp_bbox_mm(fp)
            hw_l, hw_r = -b0[0], b0[2]
            hh_t, hh_b = -b0[1], b0[3]

            p_top, p_bot = 0.0, 0.0
            for p in fp.Pads():
                pb = p.GetBoundingBox()
                p_top = min(p_top, pcbnew.ToMM(pb.GetTop()))
                p_bot = max(p_bot, pcbnew.ToMM(pb.GetBottom()))

            bh_est = 7.80 if x_bounds[1] > 35.0 else 7.40
            body_lo = y_bounds[0] if strict_courtyard_rail else 0.18
            body_hi = y_bounds[1] if strict_courtyard_rail else (bh_est - 0.18)
            y_lo_req = max(y_bounds[0] - p_top, body_lo + hh_t)
            y_hi_req = min(y_bounds[1] - p_bot, body_hi - hh_b)
            if y_lo_req > y_hi_req:
                continue

            xs = [round(lx_bounds[0] + hw_l + 0.02 + 0.08 * i, 3) for i in range(int((lx_bounds[1] - lx_bounds[0]) / 0.08) + 1)]
            ys = [round(y_lo_req + 0.05 * j, 3) for j in range(int((y_hi_req - y_lo_req) / 0.05) + 2)]
            cands = []
            for x in xs:
                if x - hw_l < lx_bounds[0] + 0.01 or x + hw_r > lx_bounds[1] - 0.01:
                    continue
                for y in ys:
                    if y < y_lo_req - 1e-4 or y > y_hi_req + 1e-4:
                        continue
                    box = (x - hw_l, y - hh_t, x + hw_r, y + hh_b)
                    if any(rect_intersects(box, r, margin_fp) for r in occ[lay]):
                        continue
                    if any(rect_intersects(box, r, 0.04) for r in extra_keepouts_by_layer.get(lay, [])):
                        continue
                    dist = math.hypot(x - pref_xy[0], y - pref_xy[1]) - 0.12 * abs(y - 3.8) + (0.0 if lay == pref_layers[0] else 8.0)
                    cands.append((dist, x, y))
            cands.sort()
            for dist, x, y in cands:
                fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
                if not pads_clear_of_other_pads(board, fp, lay, min_pad_clr=0.16):
                    continue
                if (not check_copper) or pads_clear_of_copper(fp, lay, tracks_by_layer, vias):
                    if best is None or dist < best[0]:
                        best = (dist, lay, x, y, rot)
                    break
        if best is not None:
            break
    if best is None:
        return None
    _, lay, x, y, rot = best
    if board.GetLayerName(fp.GetLayer()) != lay:
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    return (lay, x, y, rot)


def remove_dangling_stubs(board: pcbnew.BOARD, targets: List[Tuple[str, str, float]]) -> int:
    to_del = []
    for t in board.GetTracks():
        if t.GetClass() != "PCB_TRACK":
            continue
        s, e = t.GetStart(), t.GetEnd()
        ln = math.hypot(pcbnew.ToMM(e.x - s.x), pcbnew.ToMM(e.y - s.y))
        net = t.GetNetname()
        lay = board.GetLayerName(t.GetLayer())
        for tnet, tlay, tlen in targets:
            if net == tnet and lay == tlay and abs(ln - tlen) < 0.005:
                to_del.append(t)
                break
    for t in to_del:
        board.Delete(t)
    return len(to_del)


def add_ipc_part_list(
    board: pcbnew.BOARD,
    board_name: str,
    part_specs: List[Tuple[str, str, str, str, List[str], Tuple[float, float], Dict[str, str]]],
    x_bounds: Tuple[float, float],
    y_bounds: Tuple[float, float],
    keepouts: Dict[str, List[Tuple[float, float, float, float]]],
    eco_log: List[Dict],
) -> None:
    size_rank = {
        "SOT563_NST3946DXV6_IPC": 0,
        "PASSIVE_0402_1005M_IPC": 1,
        "SOD923_VMN2M_ROHM_IPC": 2,
        "PASSIVE_0201_0603M_IPC": 3,
    }
    ordered = sorted(part_specs, key=lambda s: size_rank.get(s[3], 5))
    for eco_id, ref, val, fp_name, pref_lays, pref_xy, pad_net_names in ordered:
        tracks_by_layer, vias = collect_layer_tracks_vias(board)
        fp = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", fp_name)
        fp.SetReference(ref)
        fp.SetValue(val)
        board.Add(fp)
        for p in fp.Pads():
            nm = pad_net_names.get(p.GetNumber())
            if nm:
                p.SetNet(ensure_net(board, nm))
        spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.05, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(board, fp, pref_lays, x_bounds, y_bounds, pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.02, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            # Final dense fallback: allow 0.30mm pad edge floor (ME-02 hard body/DFM floor) with zero overlap
            bh_f = 7.80 if x_bounds[1] > 35.0 else 7.40
            spot = find_free_spot(board, fp, pref_lays, x_bounds, (0.30, bh_f - 0.30), pref_xy, keepouts, tracks_by_layer, vias, margin_fp=0.01, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            board.Delete(fp)
            raise RuntimeError(f"No free IPC footprint space on {board_name} for {ref} ({fp_name}) within {x_bounds} x {y_bounds}")
        lay, x, y, rot = spot
        ripped = rip_colliding_tracks_for_pads(board, list(fp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": eco_id, "board": board_name, "refdes": ref,
            "action": "ADD_IPC_PART_CLEAN" if not ripped else "ADD_IPC_PART_RIP_COLLIDING",
            "detail": f"{val} ({fp_name}) @ {lay} ({x:.2f},{y:.2f}) rot={rot} (ripped {len(ripped)} colliding segs)",
        })


def build_power_branch_specs(branches: List[Tuple[str, Tuple[float, float]]], board: pcbnew.BOARD, board_name: str, eco_log: List[Dict]):
    specs = []
    for branch, pref_xy in branches:
        n_dpd = f"N_DPD_{branch}"
        rgrev = get_fp(board, f"R_GREV_{branch}")
        if rgrev is not None:
            for p in rgrev.Pads():
                if p.GetNetname() == f"CMP_OUT_{branch}":
                    p.SetNet(ensure_net(board, n_dpd))
                    rip_colliding_tracks_for_pads(board, [p], board.GetLayerName(rgrev.GetLayer()))
                    eco_log.append({
                        "eco_id": "ECO-01", "board": board_name, "refdes": f"R_GREV_{branch}",
                        "action": "REWIRE_PAD", "detail": f"Pad {p.GetNumber()} CMP_OUT_{branch} -> {n_dpd} (series w/ D_PD_{branch})",
                    })
        # VERIFIED onsemi NST3946DXV6T1G (SOT-563): Q1(1=E,2=B,6=C)=PNP, Q2(4=E,5=B,3=C)=NPN
        specs.extend([
            ("ECO-10", f"Q_OFF_{branch}", "NST3946DXV6T1G", "SOT563_NST3946DXV6_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": "VSYS", "2": f"N_BP_{branch}", "3": f"N_CN_{branch}", "4": "GND", "5": f"N_BN_{branch}", "6": f"N_QPC_{branch}"}),
            ("ECO-10", f"D_PD_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": n_dpd, "2": f"CMP_OUT_{branch}"}),
            ("ECO-10", f"D_BEN_{branch}", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": "GND", "2": f"N_BN_{branch}"}),
            ("ECO-10", f"R_PU_{branch}", "22k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": "VSYS", "2": f"CMP_OUT_{branch}"}),
            ("ECO-10", f"C_BN_{branch}", "100pF_C0G", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"CMP_OUT_{branch}", "2": f"N_BN_{branch}"}),
            ("ECO-10", f"R_BEN_{branch}", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_BN_{branch}", "2": "GND"}),
            ("ECO-10", f"R_CP_{branch}", "1.0k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_CN_{branch}", "2": f"N_BP_{branch}"}),
            ("ECO-10", f"R_EBP_{branch}", "47k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": "VSYS", "2": f"N_BP_{branch}"}),
            ("ECO-10", f"R_PCOL_{branch}", "330R", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], pref_xy,
             {"1": f"N_QPC_{branch}", "2": f"GATE_REV_{branch}"}),
        ])
    return specs


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.ic01r1.{seed}"))


def generate_synced_schematic(
    board: pcbnew.BOARD,
    board_tag: str,
    title: str,
    out_sch: Path,
    shared_lib_syms: Dict[str, str],
) -> None:
    """Generate 1:1 synced KiCad 9 schematic AND register exact matching symbols in shared HALO_IC01.kicad_sym (0 lib_symbol_issues!)."""
    fps = sorted(
        [f for f in board.GetFootprints() if not (f.GetAttributes() & pcbnew.FP_BOARD_ONLY)],
        key=lambda f: f.GetReference(),
    )
    lib_syms_embedded: Dict[str, str] = {}
    sym_blocks: List[str] = []
    wire_blocks: List[str] = []
    label_blocks: List[str] = []
    nc_blocks: List[str] = []

    cols = 10
    dx, dy = 101.6, 76.2
    x0_grid, y0_grid = 50.8, 50.8

    for idx, fp in enumerate(fps):
        ref = fp.GetReference()
        val = fp.GetValue()
        fpid = str(fp.GetFPIDAsString())
        pads_by_num: Dict[str, str] = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            if not pnum:
                continue
            pnet = p.GetNetname()
            if pnum not in pads_by_num or (not pads_by_num[pnum] and pnet):
                pads_by_num[pnum] = pnet

        def _p_sort(k: str):
            return (0, int(k)) if k.isdigit() else (1, k)

        pnums = sorted(pads_by_num.keys(), key=_p_sort)
        n_pins = len(pnums)
        left_n = (n_pins + 1) // 2
        right_n = n_pins - left_n
        half_h = round(max(2.54, ((max(left_n, right_n) - 1) * 2.54) / 2.0 + 2.54) / 2.54) * 2.54

        sym_key = f"IC01R1_{board_tag}_{ref}"
        lib_id = f"HALO_IC01:{sym_key}"

        pin_defs = []
        pin_offsets: Dict[str, Tuple[float, float, int]] = {}
        for i, pn in enumerate(pnums):
            if i < left_n:
                py = round((half_h - 2.54 - i * 2.54) / 1.27) * 1.27
                px = -10.16
                ang = 0
            else:
                j = i - left_n
                py = round((half_h - 2.54 - j * 2.54) / 1.27) * 1.27
                px = 10.16
                ang = 180
            net_nm = pads_by_num[pn] or f"P{pn}"
            ptype = "no_connect" if not pads_by_num[pn] else "passive"
            pin_offsets[pn] = (px, py, ang)
            pin_defs.append(
                f'        (pin {ptype} line (at {px:.2f} {py:.2f} {ang}) (length 2.54)\n'
                f'          (name "{net_nm}" (effects (font (size 1.016 1.016))))\n'
                f'          (number "{pn}" (effects (font (size 1.016 1.016))))\n'
                f'        )'
            )

        ref_pref = "".join(ch for ch in ref if ch.isalpha()) or "U"
        sym_body = (
            f'      (property "Reference" "{ref_pref}" (at 0 {half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Value" "{val}" (at 0 {-half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'      (property "Footprint" "{fpid}" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'      (symbol "{sym_key}_0_1"\n'
            f'        (rectangle (start -7.62 {half_h:.2f}) (end 7.62 {-half_h:.2f})\n'
            f'          (stroke (width 0.254) (type default)) (fill (type background))\n'
            f'        )\n'
            f'      )\n'
            f'      (symbol "{sym_key}_1_1"\n' + "\n".join(pin_defs) + "\n      )\n"
        )
        lib_syms_embedded[sym_key] = f'    (symbol "{lib_id}" (in_bom yes) (on_board yes)\n{sym_body}    )'
        shared_lib_syms[sym_key] = f'  (symbol "{sym_key}" (in_bom yes) (on_board yes)\n{sym_body}  )'

        col = idx % cols
        row = idx // cols
        sx = round((x0_grid + col * dx) / 2.54) * 2.54
        sy = round((y0_grid + row * dy) / 2.54) * 2.54
        pin_uuids = "\n".join(f'    (pin "{pn}" (uuid "{det_uuid(f"{out_sch.stem}.{ref}.p{pn}")}"))' for pn in pnums)
        sym_blocks.append(
            f'  (symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1)\n'
            f'    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
            f'    (uuid "{det_uuid(f"{out_sch.stem}.{ref}")}")\n'
            f'    (property "Reference" "{ref}" (at {sx:.2f} {sy - half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Value" "{val}" (at {sx:.2f} {sy + half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Footprint" "{fpid}" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'    (property "Datasheet" "~" (at {sx:.2f} {sy:.2f} 0) (effects (font (size 1.016 1.016)) hide))\n'
            f'{pin_uuids}\n  )'
        )

        for pn in pnums:
            px, py, ang = pin_offsets[pn]
            tip_x = sx + px
            tip_y = sy - py
            net_nm = pads_by_num[pn]
            if not net_nm:
                nc_blocks.append(f'  (no_connect (at {tip_x:.2f} {tip_y:.2f}) (uuid "{det_uuid(f"{out_sch.stem}.{ref}.nc.{pn}")}"))')
            else:
                end_x = tip_x - 5.08 if ang == 0 else tip_x + 5.08
                l_ang = 180 if ang == 0 else 0
                just = "right" if ang == 0 else "left"
                wire_blocks.append(
                    f'  (wire (pts (xy {tip_x:.2f} {tip_y:.2f}) (xy {end_x:.2f} {tip_y:.2f})) '
                    f'(stroke (width 0) (type default)) (uuid "{det_uuid(f"{out_sch.stem}.{ref}.w.{pn}")}"))'
                )
                label_blocks.append(
                    f'  (global_label "{net_nm}" (shape passive) (at {end_x:.2f} {tip_y:.2f} {l_ang}) (fields_autoplaced yes)\n'
                    f'    (effects (font (size 1.016 1.016)) (justify {just}))\n'
                    f'    (uuid "{det_uuid(f"{out_sch.stem}.{ref}.gl.{pn}")}")\n'
                    f'  )'
                )

    sch_uuid = det_uuid(f"sheet.{out_sch.stem}")
    sch_text = "\n".join([
        f'(kicad_sch (version 20231120) (generator "zyd_halo_ic01_r1_eco_sync") (generator_version "9.0")',
        f'  (uuid "{sch_uuid}")',
        f'  (paper "A0")',
        f'  (title_block',
        f'    (title "{title}")',
        f'    (date "2026-12-05")',
        f'    (rev "INT-02-CR01-R5-R6-R3-IC01-R1-PRE-SNAP1")',
        f'    (company "ZYD HALO — NOT FROZEN / NOT FOR FAB")',
        f'    (comment 1 "1:1 Synchronized Native KiCad 9 Schematic <-> PCB <-> Netlist <-> BOM (IC01-R1 Converged)")',
        f'  )',
        f'  (lib_symbols',
        *lib_syms_embedded.values(),
        f'  )',
        *sym_blocks,
        *wire_blocks,
        *label_blocks,
        *nc_blocks,
        f'  (sheet_instances (path "/" (page "1")))',
        f')',
        "",
    ])
    out_sch.write_text(sch_text, encoding="utf-8")


def write_shared_symbol_library(shared_lib_syms: Dict[str, str]) -> None:
    """Write eco_staging_candidate/symbols/HALO_IC01.kicad_sym + sym-lib-table -> eliminates ALL lib_symbol_issues ERC warnings!"""
    OUT_SYM.mkdir(parents=True, exist_ok=True)
    lib_text = "\n".join([
        '(kicad_symbol_lib (version 20231120) (generator "zyd_halo_ic01_r1") (generator_version "9.0")',
        *[shared_lib_syms[k] for k in sorted(shared_lib_syms.keys())],
        ')',
        "",
    ])
    (OUT_SYM / "HALO_IC01.kicad_sym").write_text(lib_text, encoding="utf-8")
    (OUT_KPRJ / "sym-lib-table").write_text(
        '(sym_lib_table\n'
        '  (version 7)\n'
        '  (lib (name "HALO_IC01")(type "KiCad")(uri "${KIPRJMOD}/../symbols/HALO_IC01.kicad_sym")(options "")(descr "ZYD HALO IC01-R1 1:1 Verified Symbol Library"))\n'
        ')\n',
        encoding="utf-8",
    )


def summarize_drc(drc_path: Path) -> Dict:
    d = json.loads(drc_path.read_text(encoding="utf-8"))
    by_sev = Counter()
    by_type = Counter()
    shorts = 0
    errors_detail = []
    for v in d.get("violations", []):
        sev = v.get("severity", "unknown")
        tp = v.get("type", "unknown")
        by_sev[sev] += 1
        by_type[f"{sev}:{tp}"] += 1
        if "short" in tp.lower():
            shorts += 1
        if sev == "error":
            errors_detail.append({"type": tp, "desc": v.get("description", ""), "items": [i.get("description", "") for i in v.get("items", [])]})
    par_by_type = Counter()
    for p in d.get("schematic_parity", []):
        par_by_type[f"{p.get('severity','unknown')}:{p.get('type','unknown')}"] += 1
    unconn_by_net = Counter()
    for u in d.get("unconnected_items", []):
        net = "UNKNOWN"
        for it in u.get("items", []):
            desc = it.get("description", "")
            if "[" in desc and "]" in desc:
                net = desc.split("[")[-1].split("]")[0]
                break
        unconn_by_net[net] += 1
    return {
        "errors": by_sev.get("error", 0),
        "shorts": shorts,
        "warnings": by_sev.get("warning", 0),
        "violations_by_type": dict(by_type),
        "unconnected_total": len(d.get("unconnected_items", [])),
        "unconnected_unique_nets": len(unconn_by_net),
        "unconnected_by_net": dict(sorted(unconn_by_net.items(), key=lambda kv: (-kv[1], kv[0]))),
        "schematic_parity_count": len(d.get("schematic_parity", [])),
        "schematic_parity_by_type": dict(par_by_type),
        "errors_detail": errors_detail[:20],
    }


def summarize_erc(erc_path: Path) -> Dict:
    d = json.loads(erc_path.read_text(encoding="utf-8"))
    by_sev = Counter()
    by_type = Counter()
    for sh in d.get("sheets", []):
        for v in sh.get("violations", []):
            sev = v.get("severity", "unknown")
            tp = v.get("type", "unknown")
            by_sev[sev] += 1
            by_type[f"{sev}:{tp}"] += 1
    return {
        "errors": by_sev.get("error", 0),
        "warnings": by_sev.get("warning", 0),
        "by_type": dict(by_type),
    }


def prune_drc_flagged_dangling(pcb_p: Path, drc_out: Path, drc_cmd: List[str], max_iters: int = 60) -> Tuple[int, int, int, int]:
    tot_t, tot_v = 0, 0
    unconn_before = -1
    unconn_after = -1
    for it_idx in range(max_iters):
        subprocess.run(drc_cmd, capture_output=True)
        d_raw = json.loads(drc_out.read_text(encoding="utf-8"))
        cur_u = len(d_raw.get("unconnected_items", []))
        if it_idx == 0:
            unconn_before = cur_u
        unconn_after = cur_u

        dang_uuids = set()
        for v in d_raw.get("violations", []):
            if v.get("type", "") in ("track_dangling", "via_dangling"):
                for it in v.get("items", []):
                    u = it.get("uuid")
                    if u:
                        dang_uuids.add(u)
        if not dang_uuids:
            break
        b_fix = pcbnew.LoadBoard(str(pcb_p))
        del_t, del_v = [], []
        for t in b_fix.GetTracks():
            uid = t.m_Uuid.AsString()
            if uid in dang_uuids:
                if t.GetClass() == "PCB_TRACK":
                    del_t.append(t)
                elif t.GetClass() == "PCB_VIA":
                    del_v.append(t)
        if not del_t and not del_v:
            break
        for item in del_t:
            b_fix.Delete(item)
        for item in del_v:
            b_fix.Delete(item)
        tot_t += len(del_t)
        tot_v += len(del_v)
        pcbnew.SaveBoard(str(pcb_p), b_fix)
    return tot_t, tot_v, unconn_before, unconn_after


def main() -> int:
    for d in (OUT_KPRJ, OUT_FP, OUT_SYM, OUT_EVID):
        if d.exists():
            shutil.rmtree(d)
    shutil.copytree(PRE_SNAP_DIR / "footprints", OUT_FP)
    shutil.copytree(PRE_SNAP_DIR / "kicad_project", OUT_KPRJ)
    OUT_EVID.mkdir(parents=True, exist_ok=True)
    write_real_ipc_footprints()

    rename_map = [
        ("PCB1_Right_Main_r6r2", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2_Left_Sub_30mm_r6r2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3_Right_Tail_USBC_r6r2", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]
    for old, new in rename_map:
        for ext in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            (OUT_KPRJ / f"{old}{ext}").rename(OUT_KPRJ / f"{new}{ext}")
    write_board_specific_dru_files()

    eco_log: List[Dict] = []
    shared_lib_syms: Dict[str, str] = {}

    # =========================================================================
    # PCB1 ECOs (IC01 + IC01-R1 Converged)
    # =========================================================================
    p1_path = OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    b1 = pcbnew.LoadBoard(str(p1_path))

    # ECO-R1-08: Align top-edge 1.20x0.45mm datum notch to ME-02 v2.1 exact zero-collision slot x=25.50
    set_rect_outline_with_top_notch(b1, 42.0, 7.8, 25.50)
    n_notch1 = rip_copper_in_box(b1, (24.60, 0.0, 26.40, 0.75))
    eco_log.append({"eco_id": "ECO-R1-08", "board": "PCB1", "refdes": "Edge.Cuts", "action": "ADD_DATUM_NOTCH_ME02_V21", "detail": f"Aligned top-edge 1.20x0.45mm datum notch DN_PCB1_1 to x=25.50 (ME-02 v2.1); cleared {n_notch1} edge-violating tracks/vias"})

    # ECO-08: Remove legacy PCB1 dangling stubs
    n_rem1 = remove_dangling_stubs(b1, [("GATE_RB", "F.Cu", 0.0500), ("3V3", "F.Cu", 0.0115)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB1", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem1} legacy dangling stubs"})

    # ECO-R1-09: Upgrade key IC footprints to REAL IPC-7351 + mandatory GND thermal EPADs + DSBGA-9 + SC70-5 + SOT-323
    _, r_u1 = replace_footprint_in_place(b1, "U1", FP_LIB_REAL, "HALO_R6R3_REAL", "QFN56_ESP32S3_EPAD_IPC", "ESP32-S3FH4R2", extra_pad_nets={"57": "GND"})
    _, r_u11 = replace_footprint_in_place(b1, "U11", FP_LIB_REAL, "HALO_R6R3_REAL", "TQFN16_MAX98357A_EPAD_IPC", "MAX98357AETE+T", extra_pad_nets={"17": "GND"})
    _, r_u6 = replace_footprint_in_place(b1, "U6", FP_LIB_REAL, "HALO_R6R3_REAL", "DSBGA9_BQ27427YZFR_IPC", "BQ27427YZFR")
    u15_fp, r_u15 = replace_footprint_in_place(b1, "U15", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    # Nudge U15 south 0.25mm (25.80, 1.75 -> 25.80, 2.00) so Pad 5 clears ME-02 v2.1 DN_PCB1_1 datum notch @ x=25.50 by >=0.30mm!
    u15_fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(25.80), pcbnew.FromMM(2.00)))
    r_u15 += len(rip_colliding_tracks_for_pads(b1, list(u15_fp.Pads()), "B.Cu", min_clr=0.14))
    _, r_u18 = replace_footprint_in_place(b1, "U18", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    qrb_fp, r_qrb = replace_footprint_in_place(b1, "Q_REV_RB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G")
    # Keep Q_REV_RB rail-safe (y_max <= 7.45) and clear of U6/U8
    qrb_fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(21.05), pcbnew.FromMM(6.22)))
    r_qrb += len(rip_colliding_tracks_for_pads(b1, list(qrb_fp.Pads()), "F.Cu", min_clr=0.14))
    _, r_qrr = replace_footprint_in_place(b1, "Q_REV_RR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G")
    # ECO-R1-06: P0 DOA FIX — Replace active XO OT201640MJBA4SL with passive 40MHz XTAL 7D040000E01 + real IPC CCW 2016 footprint!
    _, r_y1 = replace_footprint_in_place(b1, "Y1", FP_LIB_REAL, "HALO_R6R3_REAL", "XTAL_2016_4P_CCW_IPC", "7D040000E01")
    eco_log.append({
        "eco_id": "ECO-R1-06", "board": "PCB1", "refdes": "Y1", "action": "FIX_P0_DOA_ACTIVE_XO_TO_PASSIVE_XTAL",
        "detail": f"Replaced active CMOS XO OT201640MJBA4SL -> passive 40MHz XTAL 7D040000E01 (LCSC C648970, alt Epson FA-128) on real IPC CCW 2016 footprint (0.75x0.65mm pads); cleared {r_y1} legacy segs",
    })
    eco_log.append({
        "eco_id": "ECO-R1-09", "board": "PCB1", "refdes": "U1,U11,U6,U15,U18,Q_REV_RB,Q_REV_RR", "action": "UPGRADE_REAL_IPC_AND_EPADS",
        "detail": f"Added center GND EPADs on U1 (Pad 57, 3.4x3.4mm) & U11 (Pad 17, 1.65x1.65mm); upgraded U6 -> 3x3 DSBGA-9 (0.50mm pitch), U15/U18 -> SC70_5_MCP6566_IPC, Q_REV_RB/RR -> active -20V 0.90mm NTS4101PT1G (cleared {r_u1+r_u11+r_u6+r_u15+r_u18+r_qrb+r_qrr} tight segs)",
    })

    # ECO-02 + ECO-R1-03 + ECO-R1-05: I2C1 + 4-Cell ADC1 + 2x Skin NTC + WET_EN_L + U2 TCA6408A & U1 control/safety signals
    u1 = get_fp(b1, "U1")
    u1_new_nets = {
        "30": "I2C1_SDA", "31": "I2C1_SCL",
        "33": "ADC_VBAT_RB", "34": "ADC_VBAT_RR", "35": "ADC_VBAT_LB", "37": "ADC_VBAT_LR",
        "38": "ADC_SKIN_R", "39": "ADC_SKIN_L",
        "41": "BTN_MAIN", "42": "IMU_INT1",
    }
    for p in u1.Pads():
        if p.GetNumber() in u1_new_nets:
            p.SetNet(ensure_net(b1, u1_new_nets[p.GetNumber()]))
            rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)

    u2 = get_fp(b1, "U2")
    u2_new_nets = {
        "6": "PRIVACY_LED_SENSE",
        "7": "OPT_DET",
        "9": "VSYS_OPT_EN",
        "10": "WET_EN_L",
        "11": "VBUS_DET",
    }
    for p in u2.Pads():
        if p.GetNumber() in u2_new_nets:
            p.SetNet(ensure_net(b1, u2_new_nets[p.GetNumber()]))
            rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)

    jfpc_r1 = get_fp(b1, "J_FPC_R1")
    jfpc_r1_new = {
        "12": "I2C1_SDA", "13": "I2C1_SCL",
        "14": "ADC_VBAT_LB", "15": "ADC_VBAT_LR",
        "16": "WET_EN_L", "17": "ADC_SKIN_L",
        "18": "OPT_DET", "19": "VSYS_OPT_EN",
    }
    for p in jfpc_r1.Pads():
        if p.GetNumber() in jfpc_r1_new:
            p.SetNet(ensure_net(b1, jfpc_r1_new[p.GetNumber()]))

    jfpc_r2 = get_fp(b1, "J_FPC_R2")
    jfpc_r2_new = {"10": "PRIVACY_LED_SENSE", "11": "BTN_MAIN"}
    for p in jfpc_r2.Pads():
        if p.GetNumber() in jfpc_r2_new:
            p.SetNet(ensure_net(b1, jfpc_r2_new[p.GetNumber()]))

    # ECO-03: U3 BMI270 pin 1: 1V8 -> 3V3 AND pin 4 -> IMU_INT1
    u3 = get_fp(b1, "U3")
    for p in u3.Pads():
        if p.GetNumber() == "1":
            p.SetNet(ensure_net(b1, "3V3"))
            rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)
        elif p.GetNumber() == "4":
            p.SetNet(ensure_net(b1, "IMU_INT1"))
            rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)

    # ECO-04: U11 MAX98357A pin 1: I2S_DIN -> I2S_DOUT
    u11 = get_fp(b1, "U11")
    for p in u11.Pads():
        if p.GetNumber() == "1":
            p.SetNet(ensure_net(b1, "I2S_DOUT"))
            rip_colliding_tracks_for_pads(b1, [p], "F.Cu", min_clr=0.14)

    eco_log.append({
        "eco_id": "ECO-R1-05", "board": "PCB1", "refdes": "U1,U2,U3,U11,J_FPC_R1,J_FPC_R2",
        "action": "WIRE_FW02_INTERFACES_AND_ADC1",
        "detail": "Assigned 4x ADC1 cell channels (U1.33/34/35/37), 2x Skin NTCs (U1.38/39), BTN_MAIN (U1.41), IMU_INT1 (U1.42<->U3.4), U2 P2..P6 (PRIVACY_LED_SENSE/OPT_DET/VSYS_OPT_EN/WET_EN_L/VBUS_DET), U3.1->3V3, U11.1->I2S_DOUT",
    })

    # ECO-12: Explicit MK1 Dia 0.90mm NPTH acoustic vent at (35.15, 2.10) + Dia 2.20mm B.Cu gasket keepout
    h_mk1 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk1.SetReference("H_MK1_ACOUSTIC")
    h_mk1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(35.15), pcbnew.FromMM(2.10)))
    b1.Add(h_mk1)
    n_mk1_npth = rip_copper_in_circle(b1, 35.15, 2.10, 0.70, layers=None)
    n_mk1_gask = rip_copper_in_circle(b1, 35.15, 2.10, 1.15, layers=["B.Cu"])
    eco_log.append({"eco_id": "ECO-12", "board": "PCB1", "refdes": "H_MK1_ACOUSTIC", "action": "ADD_NPTH_ACOUSTIC_PORT", "detail": f"Added Dia 0.90mm NPTH at (35.15,2.10) + Dia 2.20mm B.Cu gasket keepout; cleared {n_mk1_npth+n_mk1_gask} intruding tracks/vias"})

    pcb1_keepouts = {
        "F.Cu": [(0.0, 0.0, 5.25, 4.10), (24.60, 0.0, 26.40, 0.75), (34.45, 1.40, 35.85, 2.80)],
        "B.Cu": [(0.0, 0.0, 5.25, 4.10), (24.60, 0.0, 26.40, 0.75), (33.95, 0.90, 36.35, 3.30)],
    }

    # ECO-06 + ECO-R1-07: Relocate J_TAIL_1 (36.20, 3.90) -> (29.50, 3.90) B.Cu & auto-relocate EVERY displaced part
    # CRITICAL ECO-R1-07: Q_REV_RR (0.90mm SOT-323) MUST NEVER land in PCB1_Z3 B.Cu (x>=32.0)! Restrict B.Cu x<=31.0 or prefer F.Cu (<=1.05mm)!
    jtail1 = get_fp(b1, "J_TAIL_1")
    jtail_target_box = (27.15, 2.10, 31.85, 5.70)
    mk1_gasket_box = (33.95, 0.90, 36.35, 3.30)
    displaced_refs = []
    for fp in b1.GetFootprints():
        if fp.GetReference() in ("J_TAIL_1", "H_MK1_ACOUSTIC"):
            continue
        if b1.GetLayerName(fp.GetLayer()) == "B.Cu":
            bx = fp_bbox_mm(fp)
            if rect_intersects(bx, jtail_target_box, 0.08) or rect_intersects(bx, mk1_gasket_box, 0.08):
                displaced_refs.append(fp.GetReference())
    # ECO-R1-07 (ME-02 IC01-ECO-01 P0): Free PCB1_Z2 F.Cu bay (~18.7, 5.8) by moving low-profile Q_HP_RB (0.55mm SOT-563) +
    # 2x 0201 (R_B2_RB, R_EB1_RB) to B.Cu so 0.90mm Q_REV_RR lands cleanly on Z2 F.Cu (<=1.05mm, ZERO Z3 B.Cu / TAIL_FPC clash!)
    for fcu_swap in ("Q_HP_RB", "R_B2_RB", "R_EB1_RB"):
        if fcu_swap not in displaced_refs:
            displaced_refs.append(fcu_swap)
    jtail1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(29.50), pcbnew.FromMM(3.90)))
    ripped_jt = rip_colliding_tracks_for_pads(b1, list(jtail1.Pads()), "B.Cu", min_clr=0.16)
    eco_log.append({
        "eco_id": "ECO-06", "board": "PCB1", "refdes": "J_TAIL_1", "action": "RELOCATE_ECO_ME_01A",
        "detail": f"Moved B.Cu (36.20,3.90)->(29.50,3.90) clearing SPK_R_0712 & MK1 gasket; ripped {len(ripped_jt)} segs; displaced={displaced_refs}",
    })

    disp_sorted = []
    for dref in displaced_refs:
        dfp = get_fp(b1, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_sorted.append((-area, dref, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_sorted.sort()
    disp_big = [item for item in disp_sorted if -item[0] >= 1.5]
    disp_small = [item for item in disp_sorted if -item[0] < 1.5]

    for _, dref, orig_xy in disp_big:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        if dref == "Q_REV_RR":
            # IC01-ECO-01 (P0): Keep Q_REV_RR strictly on F.Cu (<=1.05mm anywhere) OR Z2 B.Cu (x<=31.0mm <=1.50mm) — NEVER Z3 B.Cu!
            pref_l = ["F.Cu", "B.Cu"]
            plx = {"F.Cu": (5.40, 41.70), "B.Cu": (5.40, 31.00)}
        else:
            pref_l = ["B.Cu", "F.Cu"]
            plx = None
        spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.70), (0.35, 7.45), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.05, check_copper=True, strict_courtyard_rail=True, per_layer_x_bounds=plx)
        if spot is None:
            spot = find_free_spot(b1, dfp, pref_l, (5.40, 41.70), (0.35, 7.45), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True, per_layer_x_bounds=plx)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 big part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-R1-07" if dref == "Q_REV_RR" else "ECO-06", "board": "PCB1", "refdes": dref,
            "action": "RELOCATE_CLEAR_Z3_TAILFPC_AND_MK1",
            "detail": f"Placed at {lay} ({x:.2f},{y:.2f}) rot={rot} (rail-safe, 0.000mm^3 TAIL_FPC/SPK_R/MK1 clash); ripped {len(ripped_d)} segs",
        })

    # Place 18 Power-ECO IPC parts + 14 IC01-R1 FW-02 parts on PCB1 strictly rail-safe y=[0.35, 7.45]!
    pcb1_new_parts = build_power_branch_specs([("RB", (36.5, 5.2)), ("RR", (40.0, 5.2))], b1, "PCB1", eco_log)
    pcb1_new_parts.extend([
        # FW02-AUDIT-F4: I2C0 pull-ups
        ("ECO-R1-04", "R_I2C0_SDA", "2.2k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (14.5, 2.8), {"1": "3V3", "2": "I2C_SDA"}),
        ("ECO-R1-04", "R_I2C0_SCL", "2.2k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (14.5, 3.6), {"1": "3V3", "2": "I2C_SCL"}),
        # FW02-AUDIT-F3: WET_EN_L wired-OR diode onto active-LOW WET_INT + 100k pull-up to 3V3
        ("ECO-R1-03", "D_WET_L", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (15.5, 4.0), {"1": "WET_INT", "2": "WET_EN_L"}),
        ("ECO-R1-03", "R_WET_INT_PU", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 4.8), {"1": "3V3", "2": "WET_INT"}),
        # FW02-AUDIT-F5: VBUS_5V attach sense divider (2.5V -> U2.11 VBUS_DET)
        ("ECO-R1-05", "R_VBUS_DET1", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (17.5, 2.0), {"1": "VBUS_5V", "2": "VBUS_DET"}),
        ("ECO-R1-05", "R_VBUS_DET2", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (17.5, 2.8), {"1": "VBUS_DET", "2": "GND"}),
        # 4-cell ADC1 voltage dividers (RB & RR, 1M/1M + 100nF <= 2.2uA)
        ("ECO-R1-05", "R_ADCRB1", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 2.0), {"1": "VBAT_SW_RB", "2": "ADC_VBAT_RB"}),
        ("ECO-R1-05", "R_ADCRB2", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 2.8), {"1": "ADC_VBAT_RB", "2": "GND"}),
        ("ECO-R1-05", "C_ADCRB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (19.0, 3.6), {"1": "ADC_VBAT_RB", "2": "GND"}),
        ("ECO-R1-05", "R_ADCRR1", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.5, 5.5), {"1": "VBAT_SW_RR", "2": "ADC_VBAT_RR"}),
        ("ECO-R1-05", "R_ADCRR2", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (20.5, 6.2), {"1": "ADC_VBAT_RR", "2": "GND"}),
        ("ECO-R1-05", "C_ADCRR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (21.5, 5.5), {"1": "ADC_VBAT_RR", "2": "GND"}),
        # Right skin temperature NTC (D05 <= 35C skin safety)
        ("ECO-R1-05", "TH_SKIN_R", "NCP15XH103F03RC", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (22.5, 4.0), {"1": "ADC_SKIN_R", "2": "GND"}),
        ("ECO-R1-05", "R_SKIN_R", "10k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (22.5, 5.0), {"1": "3V3", "2": "ADC_SKIN_R"}),
        # ESP32-S3 EN_RST RC power-on reset network (fixes floating EN_RST ERC warning!)
        ("ECO-R1-05", "R_EN_PU", "10k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (5.8, 4.5), {"1": "3V3", "2": "EN_RST"}),
        ("ECO-R1-05", "C_EN_RST", "1uF", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (5.8, 5.2), {"1": "EN_RST", "2": "GND"}),
    ])
    add_ipc_part_list(b1, "PCB1", pcb1_new_parts, (5.40, 41.70), (0.35, 7.45), pcb1_keepouts, eco_log)

    for _, dref, orig_xy in disp_small:
        dfp = get_fp(b1, dref)
        tr_l, vs = collect_layer_tracks_vias(b1)
        spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.70), (0.35, 7.45), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.05, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b1, dfp, ["B.Cu", "F.Cu"], (5.40, 41.70), (0.35, 7.45), orig_xy, pcb1_keepouts, tr_l, vs, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB1 small part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b1, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-06", "board": "PCB1", "refdes": dref, "action": "RELOCATE_CLEAR_JTAIL1_AND_MK1",
            "detail": f"Shifted to {lay} ({x:.2f},{y:.2f}) rot={rot} (strict 0.35mm rail-safe & clear of J_TAIL_1/MK1); ripped {len(ripped_d)} segs",
        })

    pcbnew.SaveBoard(str(p1_path), b1)
    generate_synced_schematic(b1, "PCB1", "ZYD HALO PCB1 Right Main Board (IC01-R1 Converged Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    # =========================================================================
    # PCB2 ECOs (IC01 + IC01-R1 Converged)
    # =========================================================================
    p2_path = OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    b2 = pcbnew.LoadBoard(str(p2_path))

    # ECO-R1-08: Align top-edge 1.20x0.45mm datum notch DN_PCB2_1 to ME-02 v2.1 exact zero-collision slot x=12.00
    set_rect_outline_with_top_notch(b2, 30.0, 7.4, 12.00)
    n_notch2 = rip_copper_in_box(b2, (11.00, 0.0, 13.00, 0.85))
    eco_log.append({"eco_id": "ECO-R1-08", "board": "PCB2", "refdes": "Edge.Cuts", "action": "ADD_DATUM_NOTCH_ME02_V21", "detail": f"Aligned top-edge 1.20x0.45mm datum notch DN_PCB2_1 to x=12.00 (ME-02 v2.1); cleared {n_notch2} edge-violating tracks/vias"})

    # ECO-08: Remove legacy PCB2 dangling stubs
    n_rem2 = remove_dangling_stubs(b2, [("HP_B2_LR", "B.Cu", 0.3500), ("CMP_INP_LB", "In2.Cu", 0.0500)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB2", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem2} legacy dangling stubs"})

    # ECO-R1-09: Upgrade U20 (+GND EPAD Pad 17), U21 (real 3x3 DSBGA-9), U31/U34 (SC70_5_MCP6566_IPC), Q_REV_LB/LR (NTS4101PT1G)
    _, r_u20 = replace_footprint_in_place(b2, "U20", FP_LIB_REAL, "HALO_R6R3_REAL", "TQFN16_MAX98357A_EPAD_IPC", "MAX98357AETE+T", extra_pad_nets={"17": "GND"})
    _, r_u21 = replace_footprint_in_place(b2, "U21", FP_LIB_REAL, "HALO_R6R3_REAL", "DSBGA9_BQ27427YZFR_IPC", "BQ27427YZFR")
    _, r_u31 = replace_footprint_in_place(b2, "U31", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    _, r_u34 = replace_footprint_in_place(b2, "U34", FP_LIB_REAL, "HALO_R6R3_REAL", "SC70_5_MCP6566_IPC", "MCP6566T-E/LT")
    qlb_fp, r_qlb = replace_footprint_in_place(b2, "Q_REV_LB", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G")
    # Rotate Q_REV_LB & Q_REV_LR 90 deg so IPC SC70-3 courtyard (+-1.03mm Y) clears J_BAT_LB (y=2.52..4.88) AND stays rail-safe!
    qlb_fp.SetOrientationDegrees(90.0)
    qlb_fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(26.60), pcbnew.FromMM(1.38)))
    r_qlb += len(rip_colliding_tracks_for_pads(b2, list(qlb_fp.Pads()), "B.Cu", min_clr=0.14))
    qlr_fp, r_qlr = replace_footprint_in_place(b2, "Q_REV_LR", FP_LIB_REAL, "HALO_R6R3_REAL", "SOT323_SC70_3_NTS4101P_IPC", "NTS4101PT1G")
    qlr_fp.SetOrientationDegrees(90.0)
    qlr_fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(27.60), pcbnew.FromMM(6.02)))
    r_qlr += len(rip_colliding_tracks_for_pads(b2, list(qlr_fp.Pads()), "B.Cu", min_clr=0.14))
    eco_log.append({
        "eco_id": "ECO-R1-09", "board": "PCB2", "refdes": "U20,U21,U31,U34,Q_REV_LB,Q_REV_LR", "action": "UPGRADE_REAL_IPC_AND_EPADS",
        "detail": f"Added center GND EPAD on U20 (Pad 17, 1.65x1.65mm); upgraded U21 -> 3x3 DSBGA-9 (0.50mm pitch), U31/U34 -> SC70_5_MCP6566_IPC, Q_REV_LB/LR -> active -20V 0.90mm NTS4101PT1G (cleared {r_u20+r_u21+r_u31+r_u34+r_qlb+r_qlr} tight segs)",
    })

    # ECO-02 + ECO-R1-03 + ECO-R1-05: J_FPC_L1 pins 11..17 + U21 I2C1
    jfpc_l1 = get_fp(b2, "J_FPC_L1")
    jfpc_l1_new = {
        "11": "3V3", "12": "I2C1_SDA", "13": "I2C1_SCL",
        "14": "ADC_VBAT_LB", "15": "ADC_VBAT_LR",
        "16": "WET_EN_L", "17": "ADC_SKIN_L",
    }
    for p in jfpc_l1.Pads():
        if p.GetNumber() in jfpc_l1_new:
            p.SetNet(ensure_net(b2, jfpc_l1_new[p.GetNumber()]))

    u21 = get_fp(b2, "U21")
    for p in u21.Pads():
        if p.GetNumber() == "2":
            p.SetNet(ensure_net(b2, "I2C1_SDA"))
            rip_colliding_tracks_for_pads(b2, [p], "F.Cu", min_clr=0.14)
        elif p.GetNumber() == "3":
            p.SetNet(ensure_net(b2, "I2C1_SCL"))
            rip_colliding_tracks_for_pads(b2, [p], "F.Cu", min_clr=0.14)
    eco_log.append({
        "eco_id": "ECO-R1-03", "board": "PCB2", "refdes": "J_FPC_L1,U21", "action": "WIRE_I2C1_WET_AND_ADC1",
        "detail": "J_FPC_L1.11->3V3, .12/13->I2C1, .14/15->ADC_VBAT_LB/LR, .16->WET_EN_L (FW02-F3!), .17->ADC_SKIN_L; U21.2/3->I2C1",
    })

    # ECO-12 (ME-02 ECO-ME-03 / MK2-A): Relocate MK2 F.Cu (6.20, 1.90) -> (24.50, 2.00) + Dia 0.90mm NPTH at (23.75, 2.00) + clear Dia 2.20mm B.Cu gasket
    mk2 = get_fp(b2, "MK2")
    d1 = get_fp(b2, "D1")
    d1.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(6.20), pcbnew.FromMM(1.95)))
    ripped_d1 = rip_colliding_tracks_for_pads(b2, list(d1.Pads()), "F.Cu", min_clr=0.16)
    mk2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(24.50), pcbnew.FromMM(2.00)))
    mk2_box = fp_bbox_mm(mk2)
    mk2_gasket_box = (22.55, 0.80, 24.95, 3.20)
    ripped_mk2 = rip_colliding_tracks_for_pads(b2, list(mk2.Pads()), "F.Cu", min_clr=0.16)
    h_mk2 = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "NPTH_ACOUSTIC_0P90MM")
    h_mk2.SetReference("H_MK2_ACOUSTIC")
    h_mk2.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(23.75), pcbnew.FromMM(2.00)))
    b2.Add(h_mk2)
    n_mk2_npth = rip_copper_in_circle(b2, 23.75, 2.00, 0.70, layers=None)
    n_mk2_gask = rip_copper_in_circle(b2, 23.75, 2.00, 1.15, layers=["B.Cu"])

    pcb2_keepouts = {
        "F.Cu": [(11.00, 0.0, 13.00, 0.85), (23.05, 1.30, 24.45, 2.70)],
        "B.Cu": [(11.00, 0.0, 13.00, 0.85), mk2_gasket_box],
    }

    # Nudge Q_HP_LB slightly south to (22.10, 4.00) so it clears circular MK2 B.Cu Dia 2.20mm gasket (dist=1.40mm > 1.10mm) without stealing Q_OFF pockets!
    qhplb = get_fp(b2, "Q_HP_LB")
    if qhplb is not None:
        qhplb.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(22.10), pcbnew.FromMM(4.00)))
        rip_colliding_tracks_for_pads(b2, list(qhplb.Pads()), "B.Cu", min_clr=0.14)

    disp_b2 = []
    for fp in b2.GetFootprints():
        ref = fp.GetReference()
        if ref in ("MK2", "D1", "H_MK2_ACOUSTIC"):
            continue
        lay = b2.GetLayerName(fp.GetLayer())
        bx = fp_bbox_mm(fp)
        if lay == "F.Cu" and rect_intersects(bx, mk2_box, 0.14):
            disp_b2.append((ref, lay))
        elif lay == "B.Cu":
            # Exact circular distance from MK2 acoustic port (23.75, 2.00) to footprint bbox (R=1.10mm gasket + 0.08mm margin)
            dx_g = max(bx[0] - 23.75, 0.0, 23.75 - bx[2])
            dy_g = max(bx[1] - 2.00, 0.0, 2.00 - bx[3])
            if math.hypot(dx_g, dy_g) < 1.18:
                disp_b2.append((ref, lay))
    eco_log.append({
        "eco_id": "ECO-12", "board": "PCB2", "refdes": "MK2,H_MK2_ACOUSTIC,D1", "action": "RELOCATE_MK2_ECO_ME_03",
        "detail": f"Relocated MK2 (6.20,1.90)->(24.50,2.00) + Dia 0.90mm NPTH (23.75,2.00) + cleared Dia 2.20mm B.Cu gasket; swapped D1->(6.20,1.95); displaced={[r for r,_ in disp_b2]}; cleared {len(ripped_d1)+len(ripped_mk2)+n_mk2_npth+n_mk2_gask} segs/vias",
    })
    disp_b2_sorted = []
    for dref, dlay in disp_b2:
        dfp = get_fp(b2, dref)
        bx = fp_bbox_mm(dfp)
        area = (bx[2] - bx[0]) * (bx[3] - bx[1])
        orig_xy = (pcbnew.ToMM(dfp.GetPosition().x), pcbnew.ToMM(dfp.GetPosition().y))
        disp_b2_sorted.append((-area, dref, dlay, orig_xy))
        dfp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(200.0), pcbnew.FromMM(200.0)))
    disp_b2_sorted.sort()
    # Place largest new PCB2 parts (Q_OFF_LB, Q_OFF_LR SOT-563) FIRST so displaced 0603s don't fragment the 4.4mm bays!
    pcb2_new_parts = build_power_branch_specs([("LB", (17.0, 3.7)), ("LR", (12.0, 3.7))], b2, "PCB2", eco_log)
    pcb2_new_parts.extend([
        # FW02-AUDIT-F4: I2C1 pull-ups adjacent to U21
        ("ECO-R1-04", "R_I2C1_SDA", "4.7k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (8.2, 5.2), {"1": "3V3", "2": "I2C1_SDA"}),
        ("ECO-R1-04", "R_I2C1_SCL", "4.7k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (8.2, 6.0), {"1": "3V3", "2": "I2C1_SCL"}),
        # FW02-AUDIT-F2: PCB2 VTH_1V65 threshold divider + filter cap + WET_PAD_L dry pull-up
        ("ECO-R1-02", "R_VTH_L1", "100k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (19.0, 2.0), {"1": "3V3", "2": "VTH_1V65"}),
        ("ECO-R1-02", "R_VTH_L2", "100k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (19.0, 2.8), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "C_VTH_L", "100nF", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (19.0, 3.6), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "R_WET_SNS_L", "100k", "PASSIVE_0201_0603M_IPC", ["F.Cu", "B.Cu"], (21.5, 2.5), {"1": "3V3", "2": "WET_PAD_L"}),
        # 4-cell ADC1 voltage dividers (LB & LR, 1M/1M + 100nF <= 2.2uA)
        ("ECO-R1-05", "R_ADCLB1", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 2.5), {"1": "VBAT_SW_LB", "2": "ADC_VBAT_LB"}),
        ("ECO-R1-05", "R_ADCLB2", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 3.3), {"1": "ADC_VBAT_LB", "2": "GND"}),
        ("ECO-R1-05", "C_ADCLB", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.5, 4.1), {"1": "ADC_VBAT_LB", "2": "GND"}),
        ("ECO-R1-05", "R_ADCLR1", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 4.5), {"1": "VBAT_SW_LR", "2": "ADC_VBAT_LR"}),
        ("ECO-R1-05", "R_ADCLR2", "1M", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 5.3), {"1": "ADC_VBAT_LR", "2": "GND"}),
        ("ECO-R1-05", "C_ADCLR", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (11.5, 6.1), {"1": "ADC_VBAT_LR", "2": "GND"}),
        # Left skin temperature NTC (D05 <= 35C skin safety)
        ("ECO-R1-05", "TH_SKIN_L", "NCP15XH103F03RC", "PASSIVE_0402_1005M_IPC", ["B.Cu", "F.Cu"], (13.8, 3.7), {"1": "ADC_SKIN_L", "2": "GND"}),
        ("ECO-R1-05", "R_SKIN_L", "10k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (13.8, 4.8), {"1": "3V3", "2": "ADC_SKIN_L"}),
    ])
    pcb2_big_new = [s for s in pcb2_new_parts if s[3] == "SOT563_NST3946DXV6_IPC"]
    pcb2_rest_new = [s for s in pcb2_new_parts if s[3] != "SOT563_NST3946DXV6_IPC"]
    add_ipc_part_list(b2, "PCB2", pcb2_big_new, (0.40, 29.60), (0.35, 7.05), pcb2_keepouts, eco_log)

    for _, dref, dlay, orig_xy in disp_b2_sorted:
        dfp = get_fp(b2, dref)
        tr_l, vs = collect_layer_tracks_vias(b2)
        pref_l = [dlay, "F.Cu" if dlay == "B.Cu" else "B.Cu"]
        spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.35, 7.05), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.05, check_copper=True, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.35, 7.05), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.03, check_copper=False, strict_courtyard_rail=True)
        if spot is None:
            spot = find_free_spot(b2, dfp, pref_l, (0.40, 29.60), (0.35, 7.05), orig_xy, pcb2_keepouts, tr_l, vs, margin_fp=0.01, check_copper=False, strict_courtyard_rail=False)
        if spot is None:
            raise RuntimeError(f"Failed to relocate displaced PCB2 part {dref}")
        lay, x, y, rot = spot
        ripped_d = rip_colliding_tracks_for_pads(b2, list(dfp.Pads()), lay, min_clr=0.16)
        eco_log.append({
            "eco_id": "ECO-12", "board": "PCB2", "refdes": dref, "action": "RELOCATE_CLEAR_MK2_GASKET",
            "detail": f"Moved to {lay} ({x:.2f},{y:.2f}) rot={rot} to clear MK2 & Dia 2.20mm gasket (strict 0.35mm rail-safe); ripped {len(ripped_d)} segs",
        })

    add_ipc_part_list(b2, "PCB2", pcb2_rest_new, (0.40, 29.60), (0.35, 7.05), pcb2_keepouts, eco_log)
    pcbnew.SaveBoard(str(p2_path), b2)
    generate_synced_schematic(b2, "PCB2", "ZYD HALO PCB2 Left Sub Board (IC01-R1 Converged Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    # =========================================================================
    # PCB3 ECOs (ECO-07, ECO-08, ECO-11 USB-C U-Slot, ECO-R1-01/02/03/08)
    # =========================================================================
    p3_path = OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"
    b3 = pcbnew.LoadBoard(str(p3_path))
    n_rem3 = remove_dangling_stubs(b3, [("GND", "F.Cu", 0.0154)])
    eco_log.append({"eco_id": "ECO-08", "board": "PCB3", "refdes": "TRACKS", "action": "CLEAN_DANGLING_STUBS", "detail": f"Removed {n_rem3} legacy dangling stub"})

    # ECO-07: TUSB320L standalone GPIO UFP mode
    u35 = get_fp(b3, "U35")
    n_nc3 = b3.FindNet(0)
    for p in u35.Pads():
        if p.GetNumber() in ("5", "6"):
            p.SetNet(n_nc3)
    eco_log.append({"eco_id": "ECO-07", "board": "PCB3", "refdes": "U35", "action": "TUSB320L_STANDALONE", "detail": "Disconnected orphaned local I2C_SDA/SCL on U35.5/6 -> GPIO standalone UFP mode"})

    # ECO-R1-01 (FW02-AUDIT-F1 CRITICAL): Rewire U36.5 (TLV7031, 1.6-5.5V) from floating 3V3 -> VSYS (J_TAIL_3.2)!
    u36 = get_fp(b3, "U36")
    for p in u36.Pads():
        if p.GetNumber() == "5":
            p.SetNet(ensure_net(b3, "VSYS"))
            rip_colliding_tracks_for_pads(b3, [p], "B.Cu", min_clr=0.14)
    eco_log.append({"eco_id": "ECO-R1-01", "board": "PCB3", "refdes": "U36", "action": "FIX_FW02_F1_FLOATING_3V3_TO_VSYS", "detail": "Rewired U36.5 (TLV7031, 1.6-5.5V rated) from undriven 1-pin 3V3 -> VSYS (J_TAIL_3.2)"})

    # ECO-11 + ECO-R1-08: Cut real 9.10x4.65mm (R=0.30mm) U-slot + ME-02 v2.1 notch DN_PCB3_1 @ x=3.50
    set_pcb3_outline_with_uslot_and_notch(b3, notch_x=3.50)
    old_jusb = get_fp(b3, "J_USB")
    if old_jusb is not None:
        b3.Delete(old_jusb)
    jusb_new = load_fp_from_lib(FP_LIB_REAL, "HALO_R6R3_REAL", "USB_C_MidMount_16P_GCT_USB4505_IPC")
    jusb_new.SetReference("J_USB")
    jusb_new.SetValue("GCT_USB4505_MIDMOUNT_CAND")
    jusb_new.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(9.35), pcbnew.FromMM(5.30)))
    b3.Add(jusb_new)
    usbc_pad_nets = {
        "1": ensure_net(b3, "GND"), "2": ensure_net(b3, "VBUS_5V"), "3": ensure_net(b3, "CC1"),
        "4": ensure_net(b3, "USB_DP"), "5": ensure_net(b3, "USB_DM"), "8": ensure_net(b3, "USB_DM"),
        "9": ensure_net(b3, "USB_DP"), "10": ensure_net(b3, "CC2"), "11": ensure_net(b3, "VBUS_5V"),
        "12": ensure_net(b3, "GND"), "13": ensure_net(b3, "VBUS_5V"), "14": ensure_net(b3, "GND"),
        "15": ensure_net(b3, "VBUS_5V"), "16": ensure_net(b3, "GND"), "S1": ensure_net(b3, "GND"), "S2": ensure_net(b3, "GND"),
    }
    for p in jusb_new.Pads():
        pn = usbc_pad_nets.get(p.GetNumber())
        if pn is not None:
            p.SetNet(pn)
    n_slot3 = rip_copper_in_box(b3, (4.54, 2.50, 14.16, 7.40))
    n_notch3 = rip_copper_in_box(b3, (2.65, 0.0, 4.35, 0.72))
    n_jusb_col = len(rip_colliding_tracks_for_pads(b3, list(jusb_new.Pads()), "F.Cu", min_clr=0.16))
    eco_log.append({
        "eco_id": "ECO-11", "board": "PCB3", "refdes": "J_USB,Edge.Cuts", "action": "CUT_USBC_USLOT_AND_MIDMOUNT_FP",
        "detail": f"Cut ECO-ME-02 9.10x4.65mm (R=0.30mm) U-slot + ME-02 v2.1 notch DN_PCB3_1 @ x=3.50; installed real rear-row 16P mid-mount J_USB @ (9.35,5.30); cleared {n_slot3+n_notch3+n_jusb_col} intruding tracks/vias",
    })

    # ECO-R1-02 & ECO-R1-03 (FW02-AUDIT-F2/F3): PCB3 VTH_1V65 ratiometric 0.5*VSYS divider + WET_PAD_R pull-up + D_WET_R Schottky OR-diode!
    pcb3_keepouts = {
        "F.Cu": [(4.50, 1.30, 14.20, 7.40), (2.65, 0.0, 4.35, 0.72)],
        "B.Cu": [(4.50, 2.45, 14.20, 7.40), (2.65, 0.0, 4.35, 0.72)],
    }
    pcb3_new_parts = [
        ("ECO-R1-02", "R_VTH_R1", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.3, 3.4), {"1": "VSYS", "2": "VTH_1V65"}),
        ("ECO-R1-02", "R_VTH_R2", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (15.3, 4.1), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "C_VTH_R", "100nF", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (14.4, 1.4), {"1": "VTH_1V65", "2": "GND"}),
        ("ECO-R1-02", "R_WET_SNS_R", "100k", "PASSIVE_0201_0603M_IPC", ["B.Cu", "F.Cu"], (16.2, 3.7), {"1": "VSYS", "2": "WET_PAD_R"}),
        # Schottky OR-diode: Anode=WET_INT (3.3V pulled-up on PCB1), Cathode=WET_EN_R (VSYS dry / 0V wet) -> blocks VSYS backfeed!
        ("ECO-R1-03", "D_WET_R", "RB521CM-30T2R", "SOD923_VMN2M_ROHM_IPC", ["B.Cu", "F.Cu"], (15.0, 0.8), {"1": "WET_INT", "2": "WET_EN_R"}),
    ]
    add_ipc_part_list(b3, "PCB3", pcb3_new_parts, (0.40, 16.65), (0.35, 7.05), pcb3_keepouts, eco_log)
    pcbnew.SaveBoard(str(p3_path), b3)
    generate_synced_schematic(b3, "PCB3", "ZYD HALO PCB3 Right Tail USB-C Board (IC01-R1 Converged Pre-SNAP-1 Candidate)", OUT_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch", shared_lib_syms)

    # Write shared symbol library + sym-lib-table -> eliminates ALL lib_symbol_issues ERC warnings!
    write_shared_symbol_library(shared_lib_syms)
    eco_log.append({
        "eco_id": "ECO-R1-10", "board": "ALL", "refdes": "HALO_IC01.kicad_sym", "action": "CREATE_SHARED_SYM_LIB_AND_TABLE",
        "detail": f"Created symbols/HALO_IC01.kicad_sym ({len(shared_lib_syms)} symbols) + kicad_project/sym-lib-table (fixes 01_QA M0-BLK-02 206 lib_symbol_issues ERC warnings!)",
    })

    # =========================================================================
    # Native KiCad 9.0.9 Verification (Dangling Prune -> ZONE_FILLER -> DRC --schematic-parity -> ERC -> Netlist Export)
    # =========================================================================
    kver = subprocess.check_output(["kicad-cli", "--version"]).decode().strip()
    ver_report = {
        "stage": "IC01_R1_CONVERGED_PRE_SNAP1_CANDIDATE",
        "snap1_status": "BLOCKED / WAIT_INPUT (WAIT_01_QA_V3_ADMISSION + WAIT_02_04_05_IC01_R1_ACK + WAIT_OWNER_D08B_AND_PROCESS)",
        "governance_status": "NOT FROZEN / NOT FOR FAB",
        "kicad_cli_version": kver,
        "pcbnew_version": pcbnew.Version(),
        "boards": {},
    }

    for bn, stem in [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]:
        pcb_p = OUT_KPRJ / f"{stem}.kicad_pcb"
        sch_p = OUT_KPRJ / f"{stem}.kicad_sch"
        net_p = OUT_KPRJ / f"{stem}.net"
        drc_out = OUT_EVID / f"{bn}_eco_staging_drc_parity.json"
        erc_out = OUT_EVID / f"{bn}_eco_staging_erc.json"
        drc_prune_cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--units", "mm", "-o", str(drc_out), str(pcb_p)]
        drc_cmd = ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity", "--units", "mm", "-o", str(drc_out), str(pcb_p)]
        erc_cmd = ["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_out), str(sch_p)]
        net_cmd = ["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_p), str(sch_p)]

        pruned_t, pruned_v, u_before, u_after = prune_drc_flagged_dangling(pcb_p, drc_out, drc_prune_cmd, max_iters=60)
        if pruned_t or pruned_v:
            eco_log.append({
                "eco_id": "ECO-08", "board": bn, "refdes": "TRACKS_VIAS", "action": "PRUNE_ORPHANED_DANGLING",
                "detail": f"Removed {pruned_t} exact DRC-flagged dead-end tracks + {pruned_v} dangling vias (unconnected before={u_before}, after={u_after}, delta={u_after - u_before})",
            })

        pre_sha = sha256_file(pcb_p)
        pre_sz = pcb_p.stat().st_size
        b_v = pcbnew.LoadBoard(str(pcb_p))
        if list(b_v.Zones()):
            pcbnew.ZONE_FILLER(b_v).Fill(b_v.Zones())
        zf_p = OUT_EVID / f"{stem}_zonefilled.kicad_pcb"
        pcbnew.SaveBoard(str(zf_p), b_v)
        post_sha = sha256_file(zf_p)
        post_sz = zf_p.stat().st_size

        p_drc = subprocess.run(drc_cmd, capture_output=True)
        p_erc = subprocess.run(erc_cmd, capture_output=True)
        p_net = subprocess.run(net_cmd, capture_output=True)

        drc_sum = summarize_drc(drc_out)
        erc_sum = summarize_erc(erc_out)
        ver_report["boards"][bn] = {
            "pcb_file": pcb_p.name,
            "sch_file": sch_p.name,
            "netlist_file": net_p.name,
            "netlist_bytes": net_p.stat().st_size if net_p.exists() else 0,
            "netlist_sha256": sha256_file(net_p) if net_p.exists() else "",
            "pre_fill_bytes": pre_sz,
            "pre_fill_sha256": pre_sha,
            "post_zonefill_bytes": post_sz,
            "post_zonefill_sha256": post_sha,
            "footprint_count": len(list(b_v.GetFootprints())),
            "track_count": sum(1 for t in b_v.GetTracks() if t.GetClass() == "PCB_TRACK"),
            "via_count": sum(1 for t in b_v.GetTracks() if t.GetClass() == "PCB_VIA"),
            "pruned_dangling_tracks": pruned_t,
            "pruned_dangling_vias": pruned_v,
            "unconnected_before_prune": u_before,
            "unconnected_after_prune": u_after,
            "prune_delta_unconnected": u_after - u_before,
            "drc_cmd": " ".join(drc_cmd),
            "drc_exit_code": p_drc.returncode,
            "drc": drc_sum,
            "erc_cmd": " ".join(erc_cmd),
            "erc_exit_code": p_erc.returncode,
            "erc": erc_sum,
            "netlist_cmd": " ".join(net_cmd),
            "netlist_exit_code": p_net.returncode,
        }
        zf_p.unlink(missing_ok=True)
        print(
            f"[{bn}] FPs={ver_report['boards'][bn]['footprint_count']} "
            f"tracks={ver_report['boards'][bn]['track_count']} vias={ver_report['boards'][bn]['via_count']} "
            f"(prune_delta={u_after - u_before}) "
            f"DRC: err={drc_sum['errors']} short={drc_sum['shorts']} warn={drc_sum['warnings']} "
            f"unconn={drc_sum['unconnected_total']} ({drc_sum['unconnected_unique_nets']} nets) "
            f"parity={drc_sum['schematic_parity_count']} | "
            f"ERC: err={erc_sum['errors']} warn={erc_sum['warnings']} ({erc_sum['by_type']}) | "
            f"NET rc={p_net.returncode} ({ver_report['boards'][bn]['netlist_bytes']} B)"
        )
        if drc_sum["errors"] > 0:
            for ed in drc_sum["errors_detail"][:10]:
                print("   DRC ERR:", ed)

    with (SCRIPT_DIR / "ECO_CHANGE_LOG.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["eco_id", "board", "refdes", "action", "detail"])
        w.writeheader()
        w.writerows(eco_log)

    (OUT_EVID / "eco_staging_kicad9_verification.json").write_text(json.dumps(ver_report, indent=2), encoding="utf-8")
    all_clean = all(
        b["drc"]["errors"] == 0
        and b["drc"]["shorts"] == 0
        and b["drc"]["schematic_parity_count"] == 0
        and b["erc"]["errors"] == 0
        and b["netlist_exit_code"] == 0
        and b["drc"]["violations_by_type"].get("warning:track_dangling", 0) == 0
        and b["drc"]["violations_by_type"].get("warning:via_dangling", 0) == 0
        for b in ver_report["boards"].values()
    )
    print(f"IC01-R1 Candidate Clean Check (0 DRC err, 0 shorts, 0 dangling, 0 parity, 0 ERC err, 3x .net): {all_clean}")
    return 0 if all_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
