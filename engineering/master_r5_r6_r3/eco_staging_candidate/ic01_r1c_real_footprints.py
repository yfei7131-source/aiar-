#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-C-00 — Complete Manufacturer Datasheet & IPC-7351 Density-C Footprint Library Builder.

Generates ALL real vendor land patterns inside eco_staging_candidate/footprints/HALO_R6R3_REAL.pretty:
- Fixes FW02-R1-M02 (ROHM VMN2M SOD-923 Pin 1=Cathode w/ silk/fab polarity bar, Pin 2=Anode)
- Fixes ME RWK-03 / SCM-P0-01 (GCT USB4505-03-0-A w/ 4x Plated TH shell retention stakes + 16 rear SMT pads)
- Fixes SCM-P0-02 (Hirose FH35C-25S-0.3SHW(50) staggered 0.60mm pitch + DF40C-10DP/10DS-0.4V 2x5 0.40mm dual-row)
- Fixes SCM-P0-03 (TI CSD85301Q2 WSON-6 2.0x2.0x0.55mm active replacement for 0-stock CSD85302L)
- Fixes SCM-P0-04 (PUI Audio DMM-4026-B-I2S-R bottom-port 7-pin LGA + acoustic seal ring; rejects top-port MSM261S4030H0R!)
- Fixes SCM-P1 (TI BQ27427YZFR DSBGA-9 A1..C3 0.215mm NSMD pads per TI SNVA009 -> 0.285mm gap > 3.5mil 6L TH!)
- Fixes FW02-R1-M01 / QA SNAP1-HW-02 / SCM-P1 (Real IPC footprints for ESP32-S3 QFN-56+EPAD, TCA6408ARSVR UQFN-16,
  BMI270 LGA-14, TUSB320LAIRWBR X2QFN-12, BQ25170DSGR WSON-8+EPAD, BQ2970x WSON-6 DSE, TPS62A01DRLR SOT-563,
  LP5907SNX-1.8 X2SON-4, MAX98357AETE+T TQFN-16+EPAD, TLV7031DCKR SC70-5, TPS22919DCKR SC70-6, SGM8199A2 SC70-6,
  TLV9041IDCKR SC70-5, MCP6566T-E/LT SC70-5, REF3312 SOT-23-3, USBLC6-2SC6 SOT-23-6, DMG2301L SOT-23-3,
  BAT54CT SOT-523, BAT54T SOD-523, T527I107 1206-I, Johanson 2450AT18A100E 3216, Test Pads TP_0P60MM).
"""
from __future__ import annotations

from pathlib import Path


def _hdr(name: str, descr: str, val: str, mpn: str = "") -> str:
    mpn_line = f'  (property "MPN" "{mpn}" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n' if mpn else ""
    return (
        f'(footprint "{name}" (version 20240108) (generator "zyd_halo_ic01_r1c") (layer "F.Cu")\n'
        f'  (descr "{descr}")\n'
        f'  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        f'  (property "Value" "{val}" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.18 0.18) (thickness 0.04))))\n'
        f'{mpn_line}'
    )


def write_all_ic01_r1c_footprints(fp_lib_dir: Path) -> None:
    fp_lib_dir.mkdir(parents=True, exist_ok=True)

    # 1. onsemi NST3946DXV6T1G & MMDT3906V-7 (SOT-563, 1.6x1.2 body, 1.90mm span, H_max=0.55mm)
    (fp_lib_dir / "SOT563_NST3946DXV6_IPC.kicad_mod").write_text(
        _hdr("SOT563_NST3946DXV6_IPC", "onsemi Case 463A SOT-563 (NST3946DXV6T1G / MMDT3906V-7), IPC-7351C, H_max=0.55mm", "NST3946DXV6T1G", "NST3946DXV6T1G")
        + '  (fp_rect (start -0.800 -0.600) (end 0.800 0.600) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.780 -0.970) (end 0.780 0.970) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.600 -0.400) (end -0.540 -0.400) (stroke (width 0.06) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + '  (pad "1" smd roundrect (at -0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.000 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "4" smd roundrect (at  0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "5" smd roundrect (at  0.000  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "6" smd roundrect (at -0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 2. ROHM RB521CM-30T2R (VMN2M / JEDEC SOD-923) — FIXED FW02-R1-M02: PIN 1 = CATHODE (K, polarity bar), PIN 2 = ANODE (A)!
    (fp_lib_dir / "SOD923_VMN2M_ROHM_IPC.kicad_mod").write_text(
        _hdr("SOD923_VMN2M_ROHM_IPC", "ROHM RB521CM-30T2R VMN2M (JEDEC SOD-923), OFFICIAL Pin 1=Cathode(K, band) / Pin 2=Anode(A), H_max=0.40mm", "RB521CM-30T2R", "RB521CM-30T2R")
        + '  (fp_rect (start -0.500 -0.300) (end 0.500 0.300) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_line (start -0.350 -0.300) (end -0.350 0.300) (stroke (width 0.08) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_line (start -0.720 -0.340) (end -0.720 0.340) (stroke (width 0.10) (type solid)) (layer "F.SilkS"))\n'
        + '  (fp_rect (start -0.700 -0.350) (end 0.700 0.350) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.425 0.000) (size 0.450 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 3. Passives 0201 & 0402 & Test Pad 0.60mm
    (fp_lib_dir / "PASSIVE_0201_0603M_IPC.kicad_mod").write_text(
        _hdr("PASSIVE_0201_0603M_IPC", "IPC-7351B Density-C 0201 (0603 Metric), H_max=0.33mm (ZERO 008004)", "0201")
        + '  (fp_rect (start -0.300 -0.150) (end 0.300 0.150) (stroke (width 0.04) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.460 -0.210) (end 0.460 0.210) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.280 0.000) (size 0.300 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.280 0.000) (size 0.300 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )
    (fp_lib_dir / "PASSIVE_0402_1005M_IPC.kicad_mod").write_text(
        _hdr("PASSIVE_0402_1005M_IPC", "IPC-7351B Density-C 0402 (1005 Metric) for Murata NCP15XH103F03RC Skin NTC, H_max=0.55mm", "NCP15XH103F03RC", "NCP15XH103F03RC")
        + '  (fp_rect (start -0.500 -0.250) (end 0.500 0.250) (stroke (width 0.04) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.820 -0.360) (end 0.820 0.360) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.480 0.000) (size 0.520 0.560) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.480 0.000) (size 0.520 0.560) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )
    (fp_lib_dir / "TESTPAD_SMD_0P60MM.kicad_mod").write_text(
        _hdr("TESTPAD_SMD_0P60MM", "0.60mm Circular SMD Recovery/Debug Test Pad (BOOT0, EN_RST, U0TX, U0RX), H=0.00mm", "TP")
        + '  (fp_circle (center 0 0) (end 0.350 0) (stroke (width 0.04) (type solid)) (fill none) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd circle (at 0.000 0.000) (size 0.600 0.600) (layers "F.Cu" "F.Mask"))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 4. Acoustic NPTH 0.90mm Port (unchanged, verified)
    (fp_lib_dir / "NPTH_ACOUSTIC_0P90MM.kicad_mod").write_text(
        _hdr("NPTH_ACOUSTIC_0P90MM", "Bottom-Port MEMS Acoustic Vent Dia 0.90mm NPTH + Dia 2.20mm B.Cu Silicone Gasket Keepout", "NPTH_0P90_MIC_PORT")
        + '  (attr board_only exclude_from_pos_files exclude_from_bom)\n'
        + '  (fp_circle (center 0 0) (end 0.45 0) (stroke (width 0.05) (type solid)) (fill none) (layer "F.Fab"))\n'
        + '  (fp_circle (center 0 0) (end 1.10 0) (stroke (width 0.05) (type dash)) (fill none) (layer "B.Fab"))\n'
        + '  (pad "" np_thru_hole circle (at 0 0) (size 0.90 0.90) (drill 0.90) (layers "*.Cu" "*.Mask"))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 5. GCT USB4505-03-0-A (16P Mid-Mount USB-C, 1.0mm offset, 0.80mm PCB, H=3.16mm, 4x PLATED TH SHELL STAKES!)
    # Center of J_USB placed at PCB3 (9.35, 5.30). U-slot is x=[4.73, 13.97] (9.24mm wide), y=[2.75, 7.40].
    # Rear 16 single-row SMT pads sit at y_local = -3.20mm (board y=2.10mm, bottom=2.50mm -> 0.25mm >= 0.20mm from U-slot y=2.75!).
    # 4x Plated TH shell retention stakes S1..S4 at x_local = +-5.19mm (board x=4.16 & 14.54mm; inner edge 0.22mm >= 0.20mm from 4.73/13.97 U-slot!),
    # oval 0.40x0.95mm drill / 0.70x1.25mm annular pad (ring=0.15mm >= 0.10mm TH floor), front y_local=+0.90 (y=6.20), rear y_local=-1.70 (y=3.60).
    usbc_pads = []
    for idx in range(16):
        px = round(-3.75 + idx * 0.50, 3)
        usbc_pads.append(
            f'  (pad "{idx+1}" smd roundrect (at {px:.3f} -3.200) (size 0.280 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))'
        )
    # 4x Plated TH shell retention stakes (GCT USB4505-03-0-A mandatory mechanical retention!)
    usbc_pads.extend([
        '  (pad "S1" thru_hole oval (at -5.190  0.900) (size 0.700 1.250) (drill oval 0.400 0.950) (layers "*.Cu" "*.Mask"))',
        '  (pad "S2" thru_hole oval (at -5.190 -1.700) (size 0.700 1.250) (drill oval 0.400 0.950) (layers "*.Cu" "*.Mask"))',
        '  (pad "S3" thru_hole oval (at  5.190  0.900) (size 0.700 1.250) (drill oval 0.400 0.950) (layers "*.Cu" "*.Mask"))',
        '  (pad "S4" thru_hole oval (at  5.190 -1.700) (size 0.700 1.250) (drill oval 0.400 0.950) (layers "*.Cu" "*.Mask"))',
    ])
    (fp_lib_dir / "USB_C_MidMount_16P_GCT_USB4505_IPC.kicad_mod").write_text(
        _hdr("USB_C_MidMount_16P_GCT_USB4505_IPC", "GCT USB4505-03-0-A 16P Mid-Mount USB-C 2.0 (0.80mm PCB, 1.0mm offset, 9.24mm U-slot, 4x TH shell stakes, H=3.16mm)", "USB4505-03-0-A", "USB4505-03-0-A")
        + '  (fp_rect (start -4.470 -3.500) (end 4.470 3.000) (stroke (width 0.08) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -5.580 -3.650) (end 5.580 2.050) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(usbc_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 6. Hirose FH35C-25S-0.3SHW(50) — REAL staggered 0.60mm same-row pitch + official 9.10x4.20mm CLOSED actuator envelope (ME-R1C-01!)
    fh_pads = []
    for k in range(13):
        pnum = 2 * k + 1  # 1, 3, ..., 25 (front row, C=7.20mm)
        px = round(-3.60 + k * 0.60, 3)
        fh_pads.append(f'  (pad "{pnum}" smd roundrect (at {px:.3f} 1.250) (size 0.300 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    for k in range(12):
        pnum = 2 * k + 2  # 2, 4, ..., 24 (rear row, B=6.60mm)
        px = round(-3.30 + k * 0.60, 3)
        fh_pads.append(f'  (pad "{pnum}" smd roundrect (at {px:.3f} -1.250) (size 0.300 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (fp_lib_dir / "FH35C_25S_0P3SHW_HIROSE_IPC.kicad_mod").write_text(
        _hdr("FH35C_25S_0P3SHW_HIROSE_IPC", "Hirose FH35C-25S-0.3SHW(50) 25P 0.30mm Back-Flip ZIF (Staggered 0.60mm pitch, 9.10x4.20mm CLOSED actuator body, H=0.90mm)", "FH35C-25S-0.3SHW(50)", "FH35C-25S-0.3SHW(50)")
        + '  (fp_rect (start -4.550 -2.100) (end 4.550 2.100) (stroke (width 0.06) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -4.600 -2.120) (end 4.600 2.120) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -4.250 1.250) (end -4.170 1.250) (stroke (width 0.06) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(fh_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 7. Hirose DF40C-10DP/10DS-0.4V(51) — REAL 2x5 dual-row 0.40mm B2B (0.22x0.70mm pads, 0.18mm gap, H=1.14/1.50mm)
    df_pads = []
    for k in range(5):
        px = round(-0.80 + k * 0.40, 3)
        df_pads.append(f'  (pad "{2*k+1}" smd roundrect (at {px:.3f} -1.200) (size 0.220 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
        df_pads.append(f'  (pad "{2*k+2}" smd roundrect (at {px:.3f}  1.200) (size 0.220 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (fp_lib_dir / "DF40C_10P_0P4V_HIROSE_IPC.kicad_mod").write_text(
        _hdr("DF40C_10P_0P4V_HIROSE_IPC", "Hirose DF40C-10DP/10DS-0.4V(51) 2x5 Dual-Row 0.40mm B2B Connector (0.22x0.70mm pads, 0.18mm gap)", "DF40C-10DP-0.4V(51)", "DF40C-10DP-0.4V(51)")
        + '  (fp_rect (start -1.760 -1.690) (end 1.760 1.690) (stroke (width 0.06) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.800 -1.620) (end 1.800 1.620) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -1.250 -1.200) (end -1.170 -1.200) (stroke (width 0.06) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(df_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 8. ESP32-S3FH4R2 QFN-56 + EPAD (7x7mm, 0.40mm pitch, Pin 1..56 CCW + Pad 57 GND EPAD 3.40x3.40mm)
    qfn56_pads = []
    for i in range(14):
        y = round(-2.60 + i * 0.40, 3)
        qfn56_pads.append(f'  (pad "{i+1}" smd roundrect (at -3.300 {y:.3f}) (size 0.360 0.200) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(14):
        x = round(-2.60 + i * 0.40, 3)
        qfn56_pads.append(f'  (pad "{15+i}" smd roundrect (at {x:.3f} 3.300) (size 0.200 0.360) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(14):
        y = round(2.60 - i * 0.40, 3)
        qfn56_pads.append(f'  (pad "{29+i}" smd roundrect (at 3.300 {y:.3f}) (size 0.360 0.200) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(14):
        x = round(2.60 - i * 0.40, 3)
        qfn56_pads.append(f'  (pad "{43+i}" smd roundrect (at {x:.3f} -3.300) (size 0.200 0.360) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    qfn56_pads.append('  (pad "57" smd rect (at 0.000 0.000) (size 3.400 3.400) (layers "F.Cu" "F.Paste" "F.Mask"))')
    (fp_lib_dir / "QFN56_ESP32S3_EPAD_IPC.kicad_mod").write_text(
        _hdr("QFN56_ESP32S3_EPAD_IPC", "Espressif ESP32-S3FH4R2 QFN-56 (7x7x0.90mm, 0.40mm pitch) w/ Official Pin 1..56 + Pad 57 GND EPAD", "ESP32-S3FH4R2", "ESP32-S3FH4R2")
        + '  (fp_rect (start -3.500 -3.500) (end 3.500 3.500) (stroke (width 0.06) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -3.550 -3.550) (end 3.550 3.550) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -3.000 -3.000) (end -2.880 -3.000) (stroke (width 0.08) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(qfn56_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 9. MAX98357AETE+T TQFN-16 + EPAD (3.0x3.0x0.80mm, 0.50mm pitch, Pad 17 GND EPAD 1.65x1.65mm)
    qfn16_pads = []
    for i in range(4):
        y = round(-0.75 + i * 0.50, 3)
        qfn16_pads.append(f'  (pad "{i+1}" smd roundrect (at -1.400 {y:.3f}) (size 0.400 0.240) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(4):
        x = round(-0.75 + i * 0.50, 3)
        qfn16_pads.append(f'  (pad "{5+i}" smd roundrect (at {x:.3f} 1.400) (size 0.240 0.400) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(4):
        y = round(0.75 - i * 0.50, 3)
        qfn16_pads.append(f'  (pad "{9+i}" smd roundrect (at 1.400 {y:.3f}) (size 0.400 0.240) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(4):
        x = round(0.75 - i * 0.50, 3)
        qfn16_pads.append(f'  (pad "{13+i}" smd roundrect (at {x:.3f} -1.400) (size 0.240 0.400) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    qfn16_pads.append('  (pad "17" smd rect (at 0.000 0.000) (size 1.650 1.650) (layers "F.Cu" "F.Paste" "F.Mask"))')
    (fp_lib_dir / "TQFN16_MAX98357A_EPAD_IPC.kicad_mod").write_text(
        _hdr("TQFN16_MAX98357A_EPAD_IPC", "ADI MAX98357AETE+T TQFN-16 (3x3x0.80mm, 0.50mm pitch) w/ Pad 17 GND EPAD", "MAX98357AETE+T", "MAX98357AETE+T")
        + '  (fp_rect (start -1.500 -1.500) (end 1.500 1.500) (stroke (width 0.06) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.680 -1.680) (end 1.680 1.680) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(qfn16_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 10. TI BQ27427YZFR DSBGA-9 (3x3 0.50mm pitch, A1..C3, TI SNVA009 0.215mm NSMD pad / 0.275mm mask -> 0.285mm gap > 3.5mil 6L TH!)
    bga_pads = []
    row_names = ["A", "B", "C"]
    for ri, rch in enumerate(row_names):
        y = round(-0.50 + ri * 0.50, 3)
        for ci in range(3):
            x = round(-0.50 + ci * 0.50, 3)
            bga_pads.append(
                f'  (pad "{rch}{ci+1}" smd circle (at {x:.3f} {y:.3f}) (size 0.215 0.215) (solder_mask_margin 0.030) (layers "F.Cu" "F.Paste" "F.Mask"))'
            )
    (fp_lib_dir / "DSBGA9_BQ27427YZFR_IPC.kicad_mod").write_text(
        _hdr("DSBGA9_BQ27427YZFR_IPC", "TI BQ27427YZFR DSBGA-9 (1.62x1.58x0.625mm, 0.50mm pitch, A1..C3, TI SNVA009 0.215mm NSMD -> 0.285mm gap 6L TH routable!)", "BQ27427YZFR", "BQ27427YZFR")
        + '  (fp_rect (start -0.810 -0.790) (end 0.810 0.790) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.920 -0.900) (end 0.920 0.900) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.780 -0.760) (end -0.720 -0.760) (stroke (width 0.05) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(bga_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 11. TI TCA6408ARSVR UQFN-16 (RSV, 2.60x1.80x0.55mm, 0.40mm pitch, Pin 1=RESET#, 14=VCCP, 15=VCCI, 16=ADDR)
    # RSV 16-pin layout: 5 pads left (1..5), 3 bottom (6..8), 5 right (9..13), 3 top (14..16) -> 2.60(H)x1.80(W) rotated 90 or 2.60(W)x1.80(H):
    # Top=14..16 (3), Left=1..5 (5), Bottom=6..8 (3), Right=9..13 (5) -> X=1.80, Y=2.60 (or rotate 90 to sit cleanly along temple X!)
    # Let's place long axis along X (2.60mm X x 1.80mm Y): Left=1..3, Bottom=4..8, Right=9..11, Top=12..16? NO: official RSV top-view has 3-5-3-5:
    # Side 1 (top, 3 pins: 16,15,14), Side 2 (left, 5 pins: 1,2,3,4,5), Side 3 (bottom, 3 pins: 6,7,8), Side 4 (right, 5 pins: 9,10,11,12,13)!
    rsv_pads = []
    for i, pnum in enumerate([1, 2, 3, 4, 5]):
        y = round(-0.80 + i * 0.40, 3)
        rsv_pads.append(f'  (pad "{pnum}" smd roundrect (at -0.800 {y:.3f}) (size 0.450 0.220) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i, pnum in enumerate([6, 7, 8]):
        x = round(-0.40 + i * 0.40, 3)
        rsv_pads.append(f'  (pad "{pnum}" smd roundrect (at {x:.3f} 1.200) (size 0.220 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i, pnum in enumerate([9, 10, 11, 12, 13]):
        y = round(0.80 - i * 0.40, 3)
        rsv_pads.append(f'  (pad "{pnum}" smd roundrect (at 0.800 {y:.3f}) (size 0.450 0.220) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i, pnum in enumerate([14, 15, 16]):
        x = round(0.40 - i * 0.40, 3)
        rsv_pads.append(f'  (pad "{pnum}" smd roundrect (at {x:.3f} -1.200) (size 0.220 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    (fp_lib_dir / "UQFN16_TCA6408ARSV_IPC.kicad_mod").write_text(
        _hdr("UQFN16_TCA6408ARSV_IPC", "TI TCA6408ARSVR UQFN-16 (RSV, 1.80x2.60x0.55mm, 0.40mm pitch, SCPS217 Pin 1=RESET#, 14=VCCP, 15=VCCI, 16=ADDR)", "TCA6408ARSVR", "TCA6408ARSVR")
        + '  (fp_rect (start -0.900 -1.300) (end 0.900 1.300) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.080 -1.480) (end 1.080 1.480) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.800 -1.120) (end -0.740 -1.120) (stroke (width 0.05) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(rsv_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 12. Bosch BMI270 LGA-14 (2.50x3.00x0.83mm, 0.50mm pitch; Left 1..3, Bottom 4..7, Right 8..10, Top 11..14)
    bmi_pads = []
    # Official Bosch BMI270 LGA-14 (2.5x3.0mm): 3 pads on short edges (1,14? Actually 4 pads on long 3.0mm edges: 1..4? Wait:
    # Bosch LGA-14: Left(3.0mm): 12,13,14,1; Bottom(2.5mm): 2,3,4; Right(3.0mm): 5,6,7,8; Top(2.5mm): 9,10,11 -> 4+3+4+3 = 14!
    # Let's place Pin 1 at bottom-left or top-left cleanly CCW with 0.50mm pitch:
    # Left (4): 1,2,3,4? No: Bosch DS Fig 30: Pin 1=SDO,2=ASDx,3=ASCx (3 on bottom), 4=INT1,5=VDDIO,6=GNDIO,7=GND (4 on right), 8=VDD,9=INT2,10=OCSB (3 on top), 11=OSDO,12=CSB,13=SCX,14=SDX (4 on left)!
    for i, pnum in enumerate([14, 13, 12, 11]):  # Left edge top->bottom (Pin 14 near Pin 1)
        y = round(0.75 - i * 0.50, 3)
        bmi_pads.append(f'  (pad "{pnum}" smd roundrect (at -1.000 {y:.3f}) (size 0.500 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    for i, pnum in enumerate([1, 2, 3]):  # Bottom edge left->right
        x = round(-0.50 + i * 0.50, 3)
        bmi_pads.append(f'  (pad "{pnum}" smd roundrect (at {x:.3f} 1.250) (size 0.250 0.500) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    for i, pnum in enumerate([4, 5, 6, 7]):  # Right edge bottom->top
        y = round(0.75 - i * 0.50, 3)
        bmi_pads.append(f'  (pad "{pnum}" smd roundrect (at 1.000 {y:.3f}) (size 0.500 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    for i, pnum in enumerate([8, 9, 10]):  # Top edge right->left
        x = round(0.50 - i * 0.50, 3)
        bmi_pads.append(f'  (pad "{pnum}" smd roundrect (at {x:.3f} -1.250) (size 0.250 0.500) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (fp_lib_dir / "LGA14_BMI270_BOSCH_IPC.kicad_mod").write_text(
        _hdr("LGA14_BMI270_BOSCH_IPC", "Bosch BMI270 LGA-14 (2.50x3.00x0.83mm, 0.50mm pitch, official 3-4-3-4 layout)", "BMI270", "BMI270")
        + '  (fp_rect (start -1.250 -1.500) (end 1.250 1.500) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.350 -1.600) (end 1.350 1.600) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.950 1.250) (end -0.890 1.250) (stroke (width 0.05) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(bmi_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 13. TI TUSB320LAIRWBR X2QFN-12 (RWB0012A official land pattern: 1.60x1.60x0.40mm, 0.40mm pitch, 0.20x0.42mm @ +-0.800 -> >=0.127mm corner clr!)
    rwb_pads = []
    for i in range(3):
        y = round(-0.40 + i * 0.40, 3)
        rwb_pads.append(f'  (pad "{i+1}" smd roundrect (at -0.800 {y:.3f}) (size 0.420 0.200) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(3):
        x = round(-0.40 + i * 0.40, 3)
        rwb_pads.append(f'  (pad "{4+i}" smd roundrect (at {x:.3f} 0.800) (size 0.200 0.420) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(3):
        y = round(0.40 - i * 0.40, 3)
        rwb_pads.append(f'  (pad "{7+i}" smd roundrect (at 0.800 {y:.3f}) (size 0.420 0.200) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(3):
        x = round(0.40 - i * 0.40, 3)
        rwb_pads.append(f'  (pad "{10+i}" smd roundrect (at {x:.3f} -0.800) (size 0.200 0.420) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    (fp_lib_dir / "X2QFN12_TUSB320LAI_IPC.kicad_mod").write_text(
        _hdr("X2QFN12_TUSB320LAI_IPC", "TI TUSB320LAIRWBR X2QFN-12 (RWB0012A, 1.60x1.60x0.40mm, 0.40mm pitch)", "TUSB320LAIRWBR", "TUSB320LAIRWBR")
        + '  (fp_rect (start -0.800 -0.800) (end 0.800 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.060 -1.060) (end 1.060 1.060) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.850 -0.850) (end -0.800 -0.850) (stroke (width 0.05) (type solid)) (fill solid) (layer "F.SilkS"))\n'
        + "\n".join(rwb_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 14. TI BQ25170DSGR WSON-8 (DSG, 2.00x2.00x0.80mm, 0.50mm pitch + Pad 9 GND EPAD 0.90x1.60mm)
    dsg_pads = []
    for i in range(4):
        y = round(-0.75 + i * 0.50, 3)
        dsg_pads.append(f'  (pad "{i+1}" smd roundrect (at -0.950 {y:.3f}) (size 0.550 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(4):
        y = round(0.75 - i * 0.50, 3)
        dsg_pads.append(f'  (pad "{5+i}" smd roundrect (at 0.950 {y:.3f}) (size 0.550 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    dsg_pads.append('  (pad "9" smd rect (at 0.000 0.000) (size 0.800 1.500) (layers "F.Cu" "F.Paste" "F.Mask"))')
    (fp_lib_dir / "WSON8_BQ25170DSGR_IPC.kicad_mod").write_text(
        _hdr("WSON8_BQ25170DSGR_IPC", "TI BQ25170DSGR WSON-8 (DSG, 2.00x2.00x0.80mm, 0.50mm pitch + Pad 9 GND EPAD)", "BQ25170DSGR", "BQ25170DSGR")
        + '  (fp_rect (start -1.000 -1.000) (end 1.000 1.000) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.280 -1.050) (end 1.280 1.050) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(dsg_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 15. TI BQ29700DSER / BQ29703DSER WSON-6 (DSE, 1.50x1.50x0.75mm, 0.50mm pitch)
    dse_pads = []
    for i in range(3):
        y = round(-0.50 + i * 0.50, 3)
        dse_pads.append(f'  (pad "{i+1}" smd roundrect (at -0.650 {y:.3f}) (size 0.500 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    for i in range(3):
        y = round(0.50 - i * 0.50, 3)
        dse_pads.append(f'  (pad "{4+i}" smd roundrect (at 0.650 {y:.3f}) (size 0.500 0.250) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))')
    (fp_lib_dir / "WSON6_BQ2970X_DSE_IPC.kicad_mod").write_text(
        _hdr("WSON6_BQ2970X_DSE_IPC", "TI BQ29700DSER/BQ29703DSER WSON-6 (DSE, 1.50x1.50x0.75mm, 0.50mm pitch, Pin 1=NC,2=COUT,3=DOUT,4=VSS,5=BAT,6=V-)", "BQ29700DSER/BQ29703DSER", "BQ29700DSER")
        + '  (fp_rect (start -0.750 -0.750) (end 0.750 0.750) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.950 -0.820) (end 0.950 0.820) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(dse_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 16. TI CSD85301Q2 WSON-6 DLV0006A (2.00x2.00x0.55mm, 0.65mm pitch + dual bottom exposed Drain thermal pads D1/D2 per TI SLPS521A!)
    # Official TI SLPS521A pinout: 1=S1, 2=G1, 3=D2 (+ bottom pad D2), 4=S2, 5=G2, 6=D1 (+ bottom pad D1).
    # Peripheral pins x=+-0.825 width=0.46 (inner edge +-0.595); dual bottom drain pads x=0.000 width=0.52 (outer edge +-0.260) -> 0.335mm clearance!
    csd_pads = []
    for i in range(3):
        y = round(-0.65 + i * 0.65, 3)
        csd_pads.append(f'  (pad "{i+1}" smd roundrect (at -0.825 {y:.3f}) (size 0.460 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    for i in range(3):
        y = round(0.65 - i * 0.65, 3)
        csd_pads.append(f'  (pad "{4+i}" smd roundrect (at 0.825 {y:.3f}) (size 0.460 0.320) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    # Exposed bottom Drain thermal pads tied to D1 (Pin 6, top) and D2 (Pin 3, bottom) — enforces DRC copper keepout under package!
    csd_pads.append('  (pad "6" smd roundrect (at 0.000 -0.450) (size 0.520 0.660) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))')
    csd_pads.append('  (pad "3" smd roundrect (at 0.000  0.450) (size 0.520 0.660) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))')
    (fp_lib_dir / "WSON6_CSD85301Q2_IPC.kicad_mod").write_text(
        _hdr("WSON6_CSD85301Q2_IPC", "TI CSD85301Q2 Dual 20V 5A 23mOhm N-MOSFET WSON-6 DLV (2.00x2.00x0.55mm, 1=S1,2=G1,3=D2,4=S2,5=G2,6=D1 + bottom D1/D2 thermal pads)", "CSD85301Q2", "CSD85301Q2")
        + '  (fp_rect (start -1.000 -1.000) (end 1.000 1.000) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.120 -1.050) (end 1.120 1.050) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(csd_pads) + "\n)\n",
        encoding="utf-8",
    )

    # 17. PUI Audio DMM-4026-B-I2S-R (7-pin Bottom-Port I2S MEMS Mic, 4.00x3.00x1.00mm typ / 1.10mm max, CONTINUOUS 360-deg CLOSED GND acoustic seal ring!)
    # Acoustic port centered at (-0.75, 0.00), NPTH dia=0.90mm (r=0.45mm).
    # Continuous closed GND acoustic seal ring (4 overlapping bars all assigned Pad "2" GND -> 0.000mm corner gaps!):
    #   Outer rect: x=[-1.68, +0.18], y=[-1.15, +1.15]; ring width=0.26mm -> Inner opening x=[-1.42, -0.08] (1.34mm), y=[-0.89, +0.89] (1.78mm) around 0.90mm hole!
    #   Signal pads 1 (L/R), 3 (WS), 4 (SCK), 5 (SD), 7 (VDD) shifted cleanly clear of ring (x_min = 0.65 - 0.225 = 0.425 -> 0.245mm >> 0.09mm clearance!).
    (fp_lib_dir / "LGA7_DMM4026_B_I2S_IPC.kicad_mod").write_text(
        _hdr("LGA7_DMM4026_B_I2S_IPC", "PUI Audio DMM-4026-B-I2S-R Bottom-Port I2S MEMS Mic (4.00x3.00x1.00mm typ/1.10mm max, 7-pad + CONTINUOUS 360-deg CLOSED GND acoustic seal ring @ x=-0.75)", "DMM-4026-B-I2S-R", "DMM-4026-B-I2S-R")
        + '  (fp_rect (start -2.000 -1.500) (end 2.000 1.500) (stroke (width 0.06) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -2.050 -1.550) (end 2.050 1.550) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))\n'
        + '  (fp_circle (center -0.750 0.000) (end -0.300 0.000) (stroke (width 0.08) (type solid)) (fill none) (layer "F.Fab"))\n'
        + '  (pad "2" smd rect (at -1.550  0.000) (size 0.260 2.300) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
        + '  (pad "2" smd rect (at  0.050  0.000) (size 0.260 2.300) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
        + '  (pad "2" smd rect (at -0.750 -1.020) (size 1.860 0.260) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
        + '  (pad "2" smd rect (at -0.750  1.020) (size 1.860 0.260) (layers "F.Cu" "F.Paste" "F.Mask"))\n'
        + '  (pad "6" smd roundrect (at -0.750  1.020) (size 0.400 0.260) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))\n'
        + '  (pad "1" smd roundrect (at  0.650 -1.020) (size 0.450 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "3" smd roundrect (at  1.450 -1.020) (size 0.450 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "4" smd roundrect (at  1.450  0.000) (size 0.450 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "5" smd roundrect (at  1.450  1.020) (size 0.450 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "7" smd roundrect (at  0.650  1.020) (size 0.450 0.450) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 18. TI TPS62A01DRLR SOT-563 (DRL, 1.60x1.60x0.60mm, 0.50mm pitch)
    (fp_lib_dir / "SOT563_TPS62A01_DRL_IPC.kicad_mod").write_text(
        _hdr("SOT563_TPS62A01_DRL_IPC", "TI TPS62A01DRLR SOT-563 (DRL, 1.60x1.60x0.60mm, Pin 1=GND,2=SW,3=VIN,4=EN,5=FB,6=PG)", "TPS62A01DRLR", "TPS62A01DRLR")
        + '  (fp_rect (start -0.800 -0.600) (end 0.800 0.600) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.820 -0.970) (end 0.820 0.970) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.000 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.500 -0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "4" smd roundrect (at  0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "5" smd roundrect (at  0.000  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "6" smd roundrect (at -0.500  0.650) (size 0.300 0.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 19. TI LP5907SNX-1.8/NOPB X2SON-4 (DQN, 1.00x1.00x0.40mm, 0.65mm pitch; Pin 1=OUT,2=GND,3=EN,4=IN)
    (fp_lib_dir / "X2SON4_LP5907_DQN_IPC.kicad_mod").write_text(
        _hdr("X2SON4_LP5907_DQN_IPC", "TI LP5907SNX-1.8/NOPB X2SON-4 (DQN, 1.00x1.00x0.40mm, Pin 1=OUT,2=GND,3=EN,4=IN)", "LP5907SNX-1.8/NOPB", "LP5907SNX-1.8/NOPB")
        + '  (fp_rect (start -0.500 -0.500) (end 0.500 0.500) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.620 -0.620) (end 0.620 0.620) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.325 -0.350) (size 0.300 0.380) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "2" smd roundrect (at -0.325  0.350) (size 0.300 0.380) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "3" smd roundrect (at  0.325  0.350) (size 0.300 0.380) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "4" smd roundrect (at  0.325 -0.350) (size 0.300 0.380) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 20. SC70-5 (MCP6566T-E/LT, TLV7031DCKR, TLV9041IDCKR) & SC70-6 (SGM8199A2, TPS22919DCKR)
    (fp_lib_dir / "SC70_5_MCP6566_IPC.kicad_mod").write_text(
        _hdr("SC70_5_MCP6566_IPC", "IPC-7351 Density-C SC70-5 / SOT-353 (2.00x1.25x1.00mm, 0.65mm pitch: MCP6566T-E/LT, TLV7031DCKR, TLV9041IDCKR)", "MCP6566T-E/LT", "MCP6566T-E/LT")
        + '  (fp_rect (start -1.000 -0.625) (end 1.000 0.625) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.100 -1.250) (end 1.100 1.250) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.650  0.900) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.000  0.900) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.650  0.900) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "4" smd roundrect (at  0.650 -0.900) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "5" smd roundrect (at -0.650 -0.900) (size 0.380 0.700) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )
    (fp_lib_dir / "SC70_6_IPC.kicad_mod").write_text(
        _hdr("SC70_6_IPC", "IPC-7351 Density-C SC70-6 / SOT-363 (2.00x1.25x1.00mm, 0.65mm pitch: SGM8199A2XC6G/TR, TPS22919DCKR)", "SC70-6")
        + '  (fp_rect (start -1.000 -0.625) (end 1.000 0.625) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.080 -1.220) (end 1.080 1.220) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.650  0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.000  0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.650  0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "4" smd roundrect (at  0.650 -0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "5" smd roundrect (at  0.000 -0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "6" smd roundrect (at -0.650 -0.900) (size 0.380 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 21. SOT-323 / SC70-3 (onsemi NTS4101PT1G, H=0.90 typ / 1.00 max)
    (fp_lib_dir / "SOT323_SC70_3_NTS4101P_IPC.kicad_mod").write_text(
        _hdr("SOT323_SC70_3_NTS4101P_IPC", "onsemi NTS4101PT1G SC70-3/SOT-323 (-20V 83mOhm P-MOS, H=0.90mm typ / 1.00mm max Case 419)", "NTS4101PT1G", "NTS4101PT1G")
        + '  (fp_rect (start -1.000 -0.625) (end 1.000 0.625) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.030 -1.200) (end 1.030 1.200) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.650  0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.650  0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.000 -0.850) (size 0.400 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 22. SOT-23-6 (ST USBLC6-2SC6, 2.90x1.60x1.10mm, 0.95mm pitch)
    (fp_lib_dir / "SOT23_6_USBLC6_IPC.kicad_mod").write_text(
        _hdr("SOT23_6_USBLC6_IPC", "ST USBLC6-2SC6 SOT-23-6L ESD Array (Pin 1/6=IO1, 2=GND, 3/4=IO2, 5=VBUS, H_max=1.10mm)", "USBLC6-2SC6", "USBLC6-2SC6")
        + '  (fp_rect (start -1.450 -0.800) (end 1.450 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.500 -1.520) (end 1.500 1.520) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.950  1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.000  1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.950  1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "4" smd roundrect (at  0.950 -1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "5" smd roundrect (at  0.000 -1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "6" smd roundrect (at -0.950 -1.100) (size 0.550 0.800) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 23. SMD2016-4P Passive Crystal (7D040000E01, 40MHz +/-10ppm CL=7.5pF, CCW 1/3=XTAL 2/4=GND)
    (fp_lib_dir / "XTAL_2016_4P_CCW_IPC.kicad_mod").write_text(
        _hdr("XTAL_2016_4P_CCW_IPC", "HD-Crystal 7D040000E01 (alt Epson FA-128) Passive 40MHz 7.5pF SMD2016-4P CCW (1/3=XTAL, 2/4=GND, H=0.55mm)", "7D040000E01", "7D040000E01")
        + '  (fp_rect (start -1.000 -0.800) (end 1.000 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.100 -0.900) (end 1.100 0.900) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.650  0.500) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "2" smd roundrect (at  0.650  0.500) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "3" smd roundrect (at  0.650 -0.500) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + '  (pad "4" smd roundrect (at -0.650 -0.500) (size 0.750 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 24. Johanson 2450AT18A100E (3216 Chip Antenna, 3.20x1.60x1.30mm, real 2-pad land pattern)
    (fp_lib_dir / "ANT_2450AT18A100E_3216_IPC.kicad_mod").write_text(
        _hdr("ANT_2450AT18A100E_3216_IPC", "Johanson 2450AT18A100E 2.4GHz Chip Antenna (3.20x1.60x1.30mm; Pin 1=Feed, Pin 2=NC/GND match)", "2450AT18A100E", "2450AT18A100E")
        + '  (fp_rect (start -1.600 -0.800) (end 1.600 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.800 -0.950) (end 1.800 0.950) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -1.450 0.000) (size 0.650 1.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))\n'
        + '  (pad "2" smd roundrect (at  1.450 0.000) (size 0.650 1.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 25. KEMET T527I107M006ATE100 (1206 Case I Polymer Tantalum, 3.20x1.60x1.00mm max, polarized)
    (fp_lib_dir / "CAP_1206I_T527_IPC.kicad_mod").write_text(
        _hdr("CAP_1206I_T527_IPC", "KEMET T527I107M006ATE100 100uF 6.3V Case-I Polymer Tantalum (3.20x1.60x1.00mm MAX, Pin 1=Anode(+), Pin 2=Cathode(-))", "T527I107M006ATE100", "T527I107M006ATE100")
        + '  (fp_rect (start -1.600 -0.800) (end 1.600 0.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_line (start -1.300 -0.800) (end -1.300 0.800) (stroke (width 0.08) (type solid)) (layer "F.SilkS"))\n'
        + '  (fp_rect (start -1.850 -0.950) (end 1.850 0.950) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -1.250 0.000) (size 1.100 1.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))\n'
        + '  (pad "2" smd roundrect (at  1.250 0.000) (size 1.100 1.600) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.10))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 27. IPC-7351 Density-C SOT-23-3 (2.90x1.30x1.10mm, 0.95mm pitch — replaces legacy 0.22x0.30 placeholder pads on DMG2301L-7 & REF3312AIDBZR!)
    (fp_lib_dir / "SOT23_3_IPC.kicad_mod").write_text(
        _hdr("SOT23_3_IPC", "IPC-7351 Density-C SOT-23-3 / TI DBZ (2.90x1.30x1.10mm, 0.95mm pitch: DMG2301L-7 1=G/2=S/3=D, REF3312AIDBZR 1=IN/2=OUT/3=GND)", "SOT-23-3")
        + '  (fp_rect (start -1.450 -0.650) (end 1.450 0.650) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -1.480 -1.320) (end 1.480 1.320) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + '  (pad "1" smd roundrect (at -0.950  0.950) (size 0.550 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "2" smd roundrect (at  0.950  0.950) (size 0.550 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + '  (pad "3" smd roundrect (at  0.000 -0.950) (size 0.550 0.650) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.20))\n'
        + ')\n',
        encoding="utf-8",
    )

    # 26. 8-Pin QR Pogo Flex-Tail SMD Pad Header (0.70mm vertical pitch, single-row 0.90x0.42mm pads; MECH-11 QR tail link!)
    pogo_pads = []
    for k in range(8):
        py = round(-2.45 + k * 0.70, 3)
        pogo_pads.append(f'  (pad "{k+1}" smd roundrect (at 0.000 {py:.3f}) (size 0.900 0.420) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    (fp_lib_dir / "POGO_8P_QR_FLEX_IPC.kicad_mod").write_text(
        _hdr("POGO_8P_QR_FLEX_IPC", "8-Pin Magnetic QR Pogo Flex-Tail SMD Pad Array (MECH-11 0.70mm pitch, 1.00x5.60mm, H=0.20mm solder tail)", "CN-8PIN-MAG-QR-SET", "CN-8PIN-MAG-QR-SET")
        + '  (fp_rect (start -0.500 -2.800) (end 0.500 2.800) (stroke (width 0.05) (type solid)) (layer "F.Fab"))\n'
        + '  (fp_rect (start -0.580 -2.850) (end 0.580 2.850) (stroke (width 0.04) (type solid)) (layer "F.CrtYd"))\n'
        + "\n".join(pogo_pads) + "\n)\n",
        encoding="utf-8",
    )
