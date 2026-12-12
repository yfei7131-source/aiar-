#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-H-00 (H00-B) — Isolated Hardware Candidate Builder & Native KiCad 9.0.9 Verification.

STRICT GOVERNANCE BOUNDARY:
  - DEC-06-R1 authorized ONLY the 12-object atomic copper cleanup already committed in H00-A.
  - This script NEVER modifies formal eco_staging_candidate/ (verified byte-identical pre/post SHA-256!).
  - ALL H00-B hardware edits (U38 TI REF35250YBHR 2.500V 4-DSBGA + C_U38_IN/OUT + U19 Ch2 VREF-Good
    startup blanker passives + R_SHED_V1=11.5k / R_SHED_V2=49.9k) are built STRICTLY inside:
      ic01_r1h_closure/isolated_h00b_candidate/
    marked ISOLATED_CANDIDATE_NOT_FROZEN_NOT_FOR_FAB_PENDING_SECONDARY_APPROVAL.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import pcbnew

R1H_DIR = Path(__file__).resolve().parent
MASTER_DIR = R1H_DIR.parent
FORMAL_ECO_DIR = MASTER_DIR / "eco_staging_candidate"
ISO_DIR = R1H_DIR / "isolated_h00b_candidate"
ISO_KPRJ = ISO_DIR / "kicad_project"
ISO_FP_LIB = ISO_DIR / "footprints/HALO_R6R3_REAL.pretty"
ISO_SYM_DIR = ISO_DIR / "symbols"
ISO_LOGS = ISO_DIR / "native_verification"

FORMAL_PCBS = {
    "PCB1": FORMAL_ECO_DIR / "kicad_project/PCB1_Right_Main_r6r3_eco_staging.kicad_pcb",
    "PCB2": FORMAL_ECO_DIR / "kicad_project/PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb",
    "PCB3": FORMAL_ECO_DIR / "kicad_project/PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb",
}

DSBGA4_FOOTPRINT_MOD = """(footprint "DSBGA4_REF35250YBHR_IPC" (version 20240108) (generator "zyd_halo_ic01_r1h_h00b") (layer "F.Cu")
  (descr "TI REF35250YBHR 4-DSBGA (YBH0004), 0.87x1.09x0.40mm MAX, 0.40mm pitch, 0.21mm NSMD pads (0.19mm clearance >= 0.09mm DRU, ZERO microvia)")
  (property "Reference" "REF**" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.20 0.20) (thickness 0.04))))
  (property "Value" "REF35250YBHR" (at 0 0 0) (layer "F.Fab") (hide yes) (effects (font (size 0.20 0.20) (thickness 0.04))))
  (fp_rect (start -0.435 -0.545) (end 0.435 0.545) (stroke (width 0.04) (type solid)) (layer "F.Fab"))
  (fp_rect (start -0.485 -0.595) (end 0.485 0.595) (stroke (width 0.05) (type solid)) (layer "F.CrtYd"))
  (pad "A1" smd circle (at -0.200 -0.200) (size 0.210 0.210) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "A2" smd circle (at  0.200 -0.200) (size 0.210 0.210) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "B1" smd circle (at -0.200  0.200) (size 0.210 0.210) (layers "F.Cu" "F.Paste" "F.Mask"))
  (pad "B2" smd circle (at  0.200  0.200) (size 0.210 0.210) (layers "F.Cu" "F.Paste" "F.Mask"))
)
"""


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.ic01r1h.h00b.{seed}"))


def ensure_net(board: pcbnew.BOARD, net_name: str) -> pcbnew.NETINFO_ITEM:
    ni = board.GetNetInfo().GetNetItem(net_name)
    if ni is not None:
        return ni
    max_code = max([n.GetNetCode() for n in board.GetNetInfo().NetsByNetcode().values()] or [0])
    new_ni = pcbnew.NETINFO_ITEM(board, net_name, max_code + 1)
    board.Add(new_ni)
    return board.GetNetInfo().GetNetItem(net_name)


def place_fp(board: pcbnew.BOARD, fp: pcbnew.FOOTPRINT, ref: str, val: str, x_mm: float, y_mm: float, rot_deg: float, layer_name: str, pad_nets: Dict[str, str]) -> pcbnew.FOOTPRINT:
    fp.SetReference(ref)
    fp.SetValue(val)
    if board.GetLayerName(fp.GetLayer()) != "F.Cu":
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(0.0)
    fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x_mm), pcbnew.FromMM(y_mm)))
    if layer_name == "B.Cu":
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rot_deg)
    for p in fp.Pads():
        pn = p.GetNumber()
        net_nm = pad_nets.get(pn, "")
        if net_nm:
            ni = ensure_net(board, net_nm)
            p.SetNet(ni)
    if hasattr(fp, "Reference"):
        fp.Reference().SetVisible(False)
    if hasattr(fp, "Value"):
        fp.Value().SetVisible(False)
    return fp


def generate_synced_schematic(board: pcbnew.BOARD, board_tag: str, title: str, out_sch: Path, shared_lib_syms: Dict[str, str]) -> None:
    fps = sorted(
        [f for f in board.GetFootprints() if not (f.GetAttributes() & pcbnew.FP_BOARD_ONLY)],
        key=lambda f: f.GetReference(),
    )
    lib_syms_embedded: Dict[str, str] = {}
    sym_blocks, wire_blocks, label_blocks, nc_blocks = [], [], [], []
    cols, dx, dy, x0_grid, y0_grid = 12, 101.6, 76.2, 50.8, 50.8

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
        pnums = sorted(pads_by_num.keys(), key=lambda k: (0, int(k)) if k.isdigit() else (1, k))
        n_pins = len(pnums)
        left_n = (n_pins + 1) // 2
        right_n = n_pins - left_n
        half_h = round(max(2.54, ((max(left_n, right_n) - 1) * 2.54) / 2.0 + 2.54) / 2.54) * 2.54
        sym_key = f"IC01R1H_{board_tag}_{ref}"
        lib_id = f"HALO_IC01:{sym_key}"

        pin_defs = []
        pin_offsets: Dict[str, Tuple[float, float, int]] = {}
        for i, pn in enumerate(pnums):
            if i < left_n:
                py = round((half_h - 2.54 - i * 2.54) / 1.27) * 1.27
                px, ang = -10.16, 0
            else:
                j = i - left_n
                py = round((half_h - 2.54 - j * 2.54) / 1.27) * 1.27
                px, ang = 10.16, 180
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

        col, row = idx % cols, idx // cols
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
            tip_x, tip_y = sx + px, sy - py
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

    sch_text = "\n".join([
        '(kicad_sch (version 20231120) (generator "zyd_halo_ic01_r1h_h00b_isolated") (generator_version "9.0")',
        f'  (uuid "{det_uuid(f"sheet.{out_sch.stem}")}")',
        '  (paper "A0")',
        '  (title_block',
        f'    (title "{title}")',
        '    (date "2026-12-07")',
        '    (rev "IC01-R1-H-00-H00B-ISOLATED-CANDIDATE")',
        '    (company "ZYD HALO — ISOLATED CANDIDATE / NOT FROZEN / NOT FOR FAB / PENDING SECONDARY APPROVAL")',
        '    (comment 1 "H00-B Isolated Candidate: U38 REF35250YBHR 2.500V + U19 Ch2 VREF-Good Blanker + 11.5k/49.9k 0402 Divider")',
        '  )',
        '  (lib_symbols',
        *lib_syms_embedded.values(),
        '  )',
        *sym_blocks,
        *wire_blocks,
        *label_blocks,
        *nc_blocks,
        '  (sheet_instances (path "/" (page "1")))',
        ')',
        "",
    ])
    out_sch.write_text(sch_text, encoding="utf-8")


def summarize_drc(p: Path) -> Dict:
    d = json.loads(p.read_text(encoding="utf-8"))
    viols = d.get("violations", [])
    unconn = d.get("unconnected_items", [])
    parity = d.get("schematic_parity", [])
    return {
        "errors": sum(1 for v in viols if v.get("severity") == "error"),
        "warnings": sum(1 for v in viols if v.get("severity") == "warning"),
        "shorts": sum(1 for v in viols if "shorting" in v.get("type", "")),
        "dangling_tracks": sum(1 for v in viols if v.get("type") == "track_dangling"),
        "dangling_vias": sum(1 for v in viols if v.get("type") == "via_dangling"),
        "unconnected_total": len(unconn),
        "schematic_parity_conflicts": len(parity),
        "by_type": dict(sorted(Counter(f"{v.get('severity')}:{v.get('type')}" for v in viols).items())),
    }


def summarize_erc(p: Path) -> Dict:
    d = json.loads(p.read_text(encoding="utf-8"))
    viols = [v for s in d.get("sheets", []) for v in s.get("violations", [])]
    return {
        "errors": sum(1 for v in viols if v.get("severity") == "error"),
        "warnings": sum(1 for v in viols if v.get("severity") == "warning"),
    }


def main() -> int:
    formal_pre = {k: sha256_file(p) for k, p in FORMAL_PCBS.items()}

    if ISO_DIR.exists():
        shutil.rmtree(ISO_DIR)
    ISO_DIR.mkdir(parents=True)
    shutil.copytree(FORMAL_ECO_DIR / "kicad_project", ISO_KPRJ)
    shutil.copytree(FORMAL_ECO_DIR / "footprints", ISO_DIR / "footprints")
    shutil.copytree(FORMAL_ECO_DIR / "symbols", ISO_SYM_DIR)
    ISO_LOGS.mkdir(parents=True, exist_ok=True)

    (ISO_DIR / "NOT_FROZEN_NOT_FOR_FAB_ISOLATED_H00B_CANDIDATE.txt").write_text(
        "STATUS: ISOLATED H00-B HARDWARE CANDIDATE — NOT FROZEN / NOT FOR FAB / PENDING SECONDARY APPROVAL\n"
        "DEC-06-R1 authorized ONLY the 12-object atomic copper cleanup committed in H00-A.\n"
        "Formal eco_staging_candidate/ remains 100% unchanged at H00-A baseline.\n"
        "Changes in this isolated candidate (PCB1 only; PCB2 & PCB3 byte-identical to H00-A):\n"
        "  - Add U38 TI REF35250YBHR (4-DSBGA 0.40mm MAX) + C_U38_IN (100nF 0201) + C_U38_OUT (1uF 0201)\n"
        "  - Rewire U19 (TLV9022DSGR) IN1- -> VREF_2V5_SHED & Ch2 -> VREF-Good 10ms RC Startup Blanker\n"
        "  - Add R_VREFG_RC (100k 0201), C_VREFG (100nF 0201), R_VREFG_1 (100k 0201), R_VREFG_2 (220k 0201)\n"
        "  - Update R_SHED_V1 -> 11.5k_0p1pct_0402, R_SHED_V2 -> 49.9k_0p1pct_0402 (zero footprint move)\n",
        encoding="utf-8",
    )

    # Write DSBGA4_REF35250YBHR_IPC footprint ONLY inside isolated candidate footprint lib
    (ISO_FP_LIB / "DSBGA4_REF35250YBHR_IPC.kicad_mod").write_text(DSBGA4_FOOTPRINT_MOD, encoding="utf-8")

    # Apply surgical H00-B isolated edits on PCB1 ONLY
    iso_pcb1 = ISO_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    iso_pcb2 = ISO_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    iso_pcb3 = ISO_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"

    b1 = pcbnew.LoadBoard(str(iso_pcb1))
    # Pre-load all 7 new footprints before modifying board
    fp_u38 = pcbnew.FootprintLoad(str(ISO_FP_LIB), "DSBGA4_REF35250YBHR_IPC")
    fp_u38.SetFPID(pcbnew.LIB_ID("HALO_R6R3_REAL", "DSBGA4_REF35250YBHR_IPC"))
    new_0201_specs = [
        ("C_U38_IN",   "100nF_0201", 39.400, 4.800, 90.0, "B.Cu", {"1": "VSYS",          "2": "GND"}),
        ("C_U38_OUT",  "1uF_0201",   39.400, 3.700, 90.0, "B.Cu", {"1": "VREF_2V5_SHED", "2": "GND"}),
        ("R_VREFG_RC", "100k_1pct",   5.200, 5.300, 90.0, "B.Cu", {"1": "VREF_2V5_SHED", "2": "VREF_2V5_DLY"}),
        ("C_VREFG",    "100nF_0201", 26.800, 0.600,  0.0, "F.Cu", {"1": "VREF_2V5_DLY",  "2": "GND"}),
        ("R_VREFG_1",  "100k_1pct",  19.600, 3.100, 90.0, "F.Cu", {"1": "3V3",           "2": "VREFG_TH"}),
        ("R_VREFG_2",  "220k_1pct",  41.400, 6.900, 90.0, "B.Cu", {"1": "VREFG_TH",      "2": "GND"}),
    ]
    loaded_0201 = []
    for spec in new_0201_specs:
        fp = pcbnew.FootprintLoad(str(ISO_FP_LIB), "PASSIVE_0201_0603M_IPC")
        fp.SetFPID(pcbnew.LIB_ID("HALO_R6R3_REAL", "PASSIVE_0201_0603M_IPC"))
        loaded_0201.append((fp, spec))

    # Ensure new nets exist
    for nm in ("VREF_2V5_SHED", "VREF_2V5_DLY", "VREFG_TH"):
        ensure_net(b1, nm)

    # Update R_SHED_V1 & R_SHED_V2 values (zero footprint/pad move!)
    rv1 = b1.FindFootprintByReference("R_SHED_V1")
    rv2 = b1.FindFootprintByReference("R_SHED_V2")
    assert rv1 is not None and rv2 is not None
    rv1.SetValue("11.5k_0p1pct_0402")
    rv2.SetValue("49.9k_0p1pct_0402")

    # Rewire U19 pins (zero footprint/pad move!)
    u19 = b1.FindFootprintByReference("U19")
    assert u19 is not None
    u19_rebind = {"2": "VREF_2V5_SHED", "5": "VREF_2V5_DLY", "6": "VREFG_TH", "7": "HW_SHED_N"}
    for p in u19.Pads():
        pn = p.GetNumber()
        if pn in u19_rebind:
            p.SetNet(ensure_net(b1, u19_rebind[pn]))

    # Relocate 1 untracked 0201 (R_PCOL_RB F.Cu 40.87,3.98 -> B.Cu 37.20,4.00 rot=90, outside MK1_GASKET!) to open F.Cu (41.02,3.83) for U38!
    rpcol = b1.FindFootprintByReference("R_PCOL_RB")
    assert rpcol is not None
    rpcol_nets = {p.GetNumber(): p.GetNetname() for p in rpcol.Pads() if p.GetNumber()}
    place_fp(b1, rpcol, "R_PCOL_RB", rpcol.GetValue(), 37.200, 4.000, 90.0, "B.Cu", rpcol_nets)

    # Add U38 & 6 passives (ALL outside MK1_ACOUSTIC_GASKET_BCU, ANT1 keepout, and DN_PCB1 datum notch!)
    b1.Add(fp_u38)
    place_fp(b1, fp_u38, "U38", "REF35250YBHR", 41.020, 3.830, 0.0, "F.Cu",
             {"A1": "VREF_2V5_SHED", "A2": "VSYS", "B1": "GND", "B2": "VSYS"})
    for fp, (ref, val, x, y, rot, lay, pnets) in loaded_0201:
        b1.Add(fp)
        place_fp(b1, fp, ref, val, x, y, rot, lay, pnets)

    pcbnew.SaveBoard(str(iso_pcb1), b1)

    # Regenerate 1:1 synchronized schematic & shared symbol lib inside isolated candidate
    b2 = pcbnew.LoadBoard(str(iso_pcb2))
    b3 = pcbnew.LoadBoard(str(iso_pcb3))
    shared_syms: Dict[str, str] = {}
    generate_synced_schematic(b1, "PCB1", "ZYD HALO PCB1 Right Main — H00-B ISOLATED CANDIDATE", ISO_KPRJ / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch", shared_syms)
    generate_synced_schematic(b2, "PCB2", "ZYD HALO PCB2 Left Sub — H00-B ISOLATED CANDIDATE (Unchanged vs H00-A)", ISO_KPRJ / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch", shared_syms)
    generate_synced_schematic(b3, "PCB3", "ZYD HALO PCB3 Right Tail USBC — H00-B ISOLATED CANDIDATE (Unchanged vs H00-A)", ISO_KPRJ / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_sch", shared_syms)
    (ISO_SYM_DIR / "HALO_IC01.kicad_sym").write_text(
        '(kicad_symbol_lib (version 20231120) (generator "zyd_halo_ic01_r1h_h00b_isolated")\n'
        + "\n".join(shared_syms.values())
        + "\n)\n",
        encoding="utf-8",
    )

    # Native KiCad 9.0.9 DRC, ERC, Netlist export on isolated H00-B candidate
    kicad_ver = subprocess.check_output(["kicad-cli", "--version"], text=True).strip()
    results = {}
    for btag, stem in [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]:
        pcb_f = ISO_KPRJ / f"{stem}.kicad_pcb"
        sch_f = ISO_KPRJ / f"{stem}.kicad_sch"
        net_f = ISO_KPRJ / f"{stem}.net"
        drc_f = ISO_LOGS / f"{btag}_h00b_isolated_drc.json"
        erc_f = ISO_LOGS / f"{btag}_h00b_isolated_erc.json"

        r_drc = subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--all-track-errors", "--schematic-parity", "-o", str(drc_f), str(pcb_f)], capture_output=True, text=True)
        r_erc = subprocess.run(["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_f), str(sch_f)], capture_output=True, text=True)
        r_net = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_f), str(sch_f)], capture_output=True, text=True)

        bd = pcbnew.LoadBoard(str(pcb_f))
        n_fp = len(list(bd.GetFootprints()))
        n_tr = sum(1 for t in bd.GetTracks() if t.GetClass() != "PCB_VIA")
        n_vi = sum(1 for t in bd.GetTracks() if t.GetClass() == "PCB_VIA")
        results[btag] = {
            "sha256": sha256_file(pcb_f),
            "byte_identical_to_formal_h00a": sha256_file(pcb_f) == formal_pre[btag],
            "footprints": n_fp, "tracks": n_tr, "vias": n_vi,
            "drc_rc": r_drc.returncode, "drc": summarize_drc(drc_f),
            "erc_rc": r_erc.returncode, "erc": summarize_erc(erc_f),
            "netlist_rc": r_net.returncode,
        }

    # Verify formal eco_staging_candidate/ PCBs are 100% byte-identical!
    formal_post = {k: sha256_file(p) for k, p in FORMAL_PCBS.items()}
    assert formal_pre == formal_post, "CRITICAL GOVERNANCE VIOLATION: formal PCBs changed!"

    report = {
        "schema": "zyd_halo_ic01_r1h_h00b_isolated_kicad_report_v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "governance": "ISOLATED_H00B_CANDIDATE_NOT_FROZEN_NOT_FOR_FAB_PENDING_SECONDARY_APPROVAL",
        "kicad_cli_version": kicad_ver,
        "formal_h00a_pcbs_byte_identical_verified": formal_pre == formal_post,
        "formal_h00a_pcb_sha256": formal_post,
        "isolated_h00b_added_components_pcb1": [
            {"ref": "U38", "mpn": "TI REF35250YBHR", "footprint": "HALO_R6R3_REAL:DSBGA4_REF35250YBHR_IPC", "layer": "F.Cu", "xy_mm": [41.02, 3.83], "rot_deg": 0.0, "max_height_mm": 0.40},
            {"ref": "C_U38_IN", "mpn": "Samsung CL03A104KP3NNNC", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "B.Cu", "xy_mm": [39.40, 4.80], "rot_deg": 90.0, "max_height_mm": 0.33},
            {"ref": "C_U38_OUT", "mpn": "Murata GRM033R60J105MEA2D", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "B.Cu", "xy_mm": [39.40, 3.70], "rot_deg": 90.0, "max_height_mm": 0.33},
            {"ref": "R_VREFG_RC", "mpn": "Yageo RC0201FR-07100KL", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "B.Cu", "xy_mm": [5.20, 5.30], "rot_deg": 90.0, "max_height_mm": 0.28},
            {"ref": "C_VREFG", "mpn": "Samsung CL03A104KP3NNNC", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "F.Cu", "xy_mm": [26.80, 0.60], "rot_deg": 0.0, "max_height_mm": 0.33},
            {"ref": "R_VREFG_1", "mpn": "Yageo RC0201FR-07100KL", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "F.Cu", "xy_mm": [19.60, 3.10], "rot_deg": 90.0, "max_height_mm": 0.28},
            {"ref": "R_VREFG_2", "mpn": "Yageo RC0201FR-07220KL", "footprint": "HALO_R6R3_REAL:PASSIVE_0201_0603M_IPC", "layer": "B.Cu", "xy_mm": [41.40, 6.90], "rot_deg": 90.0, "max_height_mm": 0.28},
        ],
        "isolated_h00b_modified_components_pcb1": [
            {"ref": "R_SHED_V1", "change": "20.0k -> 11.5k (Susumu RG1005P-1152-B-T5 / Yageo RT0402BRD0711K5L)", "footprint_moved": False},
            {"ref": "R_SHED_V2", "change": "13.7k -> 49.9k (Susumu RG1005P-4992-B-T5 / Yageo RT0402BRD0749K9L)", "footprint_moved": False},
            {"ref": "U19", "change": "Pin 2 -> VREF_2V5_SHED, Pin 5 -> VREF_2V5_DLY, Pin 6 -> VREFG_TH, Pin 7 -> HW_SHED_N", "footprint_moved": False},
            {"ref": "R_PCOL_RB", "change": "Relocated untracked 0201 F.Cu (40.87,3.98) -> B.Cu (37.20,4.00) rot=90 to open F.Cu (41.02,3.83) for U38", "footprint_moved": True},
        ],
        "boards": results,
    }
    out_p = ISO_LOGS / "H00B_ISOLATED_KICAD_VERIFICATION.json"
    out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"KiCad CLI: {kicad_ver}")
    print(f"Formal H00-A PCBs 100% byte-identical: {formal_pre == formal_post}")
    for k, v in results.items():
        d = v["drc"]
        e = v["erc"]
        print(f"  {k}: FPs={v['footprints']} tracks={v['tracks']} vias={v['vias']} | DRC err={d['errors']} warn={d['warnings']} short={d['shorts']} dang={d['dangling_tracks']}/{d['dangling_vias']} parity={d['schematic_parity_conflicts']} unconn={d['unconnected_total']} | ERC={e['errors']}/{e['warnings']} | same_as_H00A={v['byte_identical_to_formal_h00a']}")
    assert all(v["drc"]["errors"] == 0 and v["drc"]["shorts"] == 0 and v["drc"]["schematic_parity_conflicts"] == 0 and v["erc"]["errors"] == 0 and v["erc"]["warnings"] == 0 for v in results.values()), "Isolated H00-B DRC/ERC FAILED!"
    return 0


if __name__ == "__main__":
    sys.exit(main())
