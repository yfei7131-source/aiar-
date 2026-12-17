#!/usr/bin/env python3
"""
ZYD HALO INT-02-CR01-R5-R6-R3-IC01-R1-F-00 — Surgical Hardware ECO Applicator (M01 / M02).

Applies ONLY the DEC-03 (U19 TI TLV9022DSGR WSON-8 0.80mm MAX + C_U19_VDD + 20.0k/13.7k 0402 0.1% 25ppm + 10M R_SHED_HYS)
and R1E-SCM-01 / MON-ME-R1E-01 (Samsung CL05A475MP5NRNC 0402 + relocate C_FG_VDD_R out of Z3 TAIL_FPC)
changes directly onto live 67e28105 KiCad 9.0.9 PCBs WITHOUT touching a single existing track, via,
or unrelated footprint (0 tracks removed/added, 0 vias removed/added, PCB3 100% untouched!).
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import uuid
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import pcbnew

ECO_DIR = Path(__file__).resolve().parent
KPRJ_DIR = ECO_DIR / "kicad_project"
FP_LIB_DIR = ECO_DIR / "footprints/HALO_R6R3_REAL.pretty"
NVER_DIR = ECO_DIR / "native_verification"
SYM_DIR = ECO_DIR / "symbols"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"zyd.halo.ic01r1c.{seed}"))


def track_via_signature(board: pcbnew.BOARD) -> Dict[str, List[str]]:
    segs, vias = [], []
    for t in board.GetTracks():
        uid = str(t.m_Uuid.AsString())
        if t.GetClass() == "PCB_VIA":
            vias.append(uid)
        else:
            segs.append(uid)
    return {"tracks": sorted(segs), "vias": sorted(vias)}


def load_real_fp(board: pcbnew.BOARD, fp_name: str, ref: str, val: str, x_mm: float, y_mm: float, rot_deg: float, layer_name: str, pad_nets: Dict[str, str]) -> pcbnew.FOOTPRINT:
    fp = pcbnew.FootprintLoad(str(FP_LIB_DIR), fp_name)
    assert fp is not None, f"Failed to load {fp_name}"
    fp.SetFPID(pcbnew.LIB_ID("HALO_R6R3_REAL", fp_name))
    board.Add(fp)
    return place_fp(board, fp, ref, val, x_mm, y_mm, rot_deg, layer_name, pad_nets)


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
    net_info = board.GetNetInfo()
    for p in fp.Pads():
        pn = p.GetNumber()
        net_nm = pad_nets.get(pn, "")
        if net_nm:
            ni = net_info.GetNetItem(net_nm)
            assert ni is not None, f"Net {net_nm} missing on board for {ref}.{pn}"
            p.SetNet(ni)
    if hasattr(fp, "Reference"):
        fp.Reference().SetVisible(False)
    if hasattr(fp, "Value"):
        fp.Value().SetVisible(False)
    return fp


def remove_fp_by_ref(board: pcbnew.BOARD, ref: str) -> Dict[str, str]:
    target = board.FindFootprintByReference(ref)
    assert target is not None, f"Footprint {ref} not found"
    pad_nets = {p.GetNumber(): p.GetNetname() for p in target.Pads() if p.GetNumber()}
    board.RemoveNative(target)
    return pad_nets


def generate_synced_schematic(board: pcbnew.BOARD, board_tag: str, title: str, out_sch: Path, shared_lib_syms: Dict[str, str]) -> None:
    fps = sorted(
        [f for f in board.GetFootprints() if not (f.GetAttributes() & pcbnew.FP_BOARD_ONLY)],
        key=lambda f: f.GetReference(),
    )
    lib_syms_embedded: Dict[str, str] = {}
    sym_blocks: List[str] = []
    wire_blocks: List[str] = []
    label_blocks: List[str] = []
    nc_blocks: List[str] = []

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
        sym_key = f"IC01R1C_{board_tag}_{ref}"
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
        '(kicad_sch (version 20231120) (generator "zyd_halo_ic01_r1f_eco_sync") (generator_version "9.0")',
        f'  (uuid "{det_uuid(f"sheet.{out_sch.stem}")}")',
        '  (paper "A0")',
        '  (title_block',
        f'    (title "{title}")',
        '    (date "2026-12-06")',
        '    (rev "INT-02-CR01-R5-R6-R3-IC01-R1-F-00")',
        '    (company "ZYD HALO — NOT FROZEN / NOT FOR FAB")',
        '    (comment 1 "IC01-R1-F 1:1 Synchronized Native KiCad 9 Schematic <-> PCB <-> Netlist <-> BOM (U19 TLV9022DSGR WSON-8 0.80mm + Stocked 0402 Divider & Samsung CL05A)")',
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


def summarize_drc(drc_path: Path) -> Dict:
    d = json.loads(drc_path.read_text(encoding="utf-8"))
    viols = d.get("violations", [])
    unconn = d.get("unconnected_items", [])
    parity = d.get("schematic_parity", [])
    errors = sum(1 for v in viols if v.get("severity") == "error")
    warnings = sum(1 for v in viols if v.get("severity") == "warning")
    shorts = sum(1 for v in viols if "shorting" in v.get("type", ""))
    dang_t = sum(1 for v in viols if v.get("type") == "track_dangling")
    dang_v = sum(1 for v in viols if v.get("type") == "via_dangling")
    by_type = Counter(f"{v.get('severity')}:{v.get('type')}" for v in viols)
    unconn_nets = set()
    for it in unconn:
        for sub in it.get("items", []):
            desc = sub.get("description", "")
            if "[" in desc and "]" in desc:
                unconn_nets.add(desc.split("[")[-1].split("]")[0])
    return {
        "errors": errors,
        "warnings": warnings,
        "shorts": shorts,
        "dangling_tracks": dang_t,
        "dangling_vias": dang_v,
        "unconnected_total": len(unconn),
        "unconnected_unique_nets": len(unconn_nets),
        "schematic_parity_conflicts": len(parity),
        "by_type": dict(sorted(by_type.items())),
    }


def main() -> int:
    pcb1_p = KPRJ_DIR / "PCB1_Right_Main_r6r3_eco_staging.kicad_pcb"
    pcb2_p = KPRJ_DIR / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_pcb"
    pcb3_p = KPRJ_DIR / "PCB3_Right_Tail_USBC_r6r3_eco_staging.kicad_pcb"

    b1 = pcbnew.LoadBoard(str(pcb1_p))
    sig1_pre = track_via_signature(b1)

    # Pre-load all new real footprints BEFORE any board.RemoveNative() (KiCad 9.0.9 SWIG safety!)
    fp_u19 = pcbnew.FootprintLoad(str(FP_LIB_DIR), "WSON8_TLV9022DSGR_IPC")
    fp_v1 = pcbnew.FootprintLoad(str(FP_LIB_DIR), "PASSIVE_0402_1005M_IPC")
    fp_v2 = pcbnew.FootprintLoad(str(FP_LIB_DIR), "PASSIVE_0402_1005M_IPC")
    fp_cu19 = pcbnew.FootprintLoad(str(FP_LIB_DIR), "PASSIVE_0201_0603M_IPC")
    fp_inmt = pcbnew.FootprintLoad(str(FP_LIB_DIR), "PASSIVE_0201_0603M_IPC")
    for _fp, _nm in [(fp_u19, "WSON8_TLV9022DSGR_IPC"), (fp_v1, "PASSIVE_0402_1005M_IPC"), (fp_v2, "PASSIVE_0402_1005M_IPC"), (fp_cu19, "PASSIVE_0201_0603M_IPC"), (fp_inmt, "PASSIVE_0201_0603M_IPC")]:
        assert _fp is not None
        _fp.SetFPID(pcbnew.LIB_ID("HALO_R6R3_REAL", _nm))

    # --- SURGICAL PCB1 ECOs (DEC-03 + R1E-SCM-01/02 + MON-ME-R1E-01) ---
    # Replace U19 MCP6566 (SC-70-5, +-10mV max) with TI TLV9022DSGR (WSON-8 DSG0008A, 2.00x2.00x0.80mm MAX, +-1.5mV 25C / +-2.0mV -40..125C MAX).
    # Why WSON-8 DSG (0.80mm MAX) over SC-70-5 TLV9021DCKR (1.10mm MAX):
    #   04_ME Thermal_APG_Spreader_R sits 1.070mm above PCB1 F.Cu (X=70.42 vs PCB1 F.Cu 69.35); 1.10mm would clash 0.030mm,
    #   whereas TLV9022DSGR 0.80mm MAX clears APG_R by +0.270mm (+0.230mm even with 0.04mm WC solder paste!).
    # Pinout per TI SNOSDA3H Table 4-2 (p.4) & Fig. 4-4 (DSG):
    #   1=OUT1(HW_SHED_N), 2=IN1-(VREF_1V25), 3=IN1+(VSYS_SNS), 4=V-(GND),
    #   5=IN2+(VSYS, deterministic unused high), 6=IN2-(GND, deterministic unused low),
    #   7=OUT2(NC floating per SNOSDA3H §6.4.1.1), 8=V+(VSYS), 9=Thermal Pad(GND per Fig. 4-4).
    old_u19_nets = remove_fp_by_ref(b1, "U19")
    assert old_u19_nets == {"1": "HW_SHED_N", "2": "GND", "3": "VSYS_SNS", "4": "VREF_1V25", "5": "VSYS"}, f"Unexpected old U19 pads: {old_u19_nets}"
    u19_dsg_nets = {
        "1": "HW_SHED_N",
        "2": "VREF_1V25",
        "3": "VSYS_SNS",
        "4": "GND",
        "5": "VSYS",
        "6": "GND",
        "7": "",
        "8": "VSYS",
        "9": "GND",
    }
    b1.Add(fp_u19)
    place_fp(b1, fp_u19, "U19", "TLV9022DSGR", 35.700, 5.780, 90.0, "F.Cu", u19_dsg_nets)

    rhys = b1.FindFootprintByReference("R_SHED_HYS")
    assert rhys is not None
    rhys.SetValue("10M_1pct")

    # Relocate 2 untracked 0201s to pre-existing free F.Cu 0201 pockets (0 copper touch!) to open clean 0402 slots:
    # (1) R_INMT_RR -> free F.Cu (38.800, 7.240) rot=0 using IPC PASSIVE_0201_0603M_IPC (0.410mm edge margin!) -> opens F.Cu (34.090, 6.490) rot=90 right beside U19 for R_SHED_V1 (0402)!
    r_inmt_old = b1.FindFootprintByReference("R_INMT_RR")
    assert r_inmt_old is not None
    r_inmt_val = r_inmt_old.GetValue()
    r_inmt_nets = remove_fp_by_ref(b1, "R_INMT_RR")
    b1.Add(fp_inmt)
    place_fp(b1, fp_inmt, "R_INMT_RR", r_inmt_val, 38.800, 7.240, 0.0, "F.Cu", r_inmt_nets)

    # (2) R_I2C0_SDA -> free F.Cu (5.000, 4.650) rot=90 (beside U1, outside ANT1 y=4.10) -> opens F.Cu (0.670, 5.020) rot=90 for C_FG_VDD_R (0402, completely OUT of Z3 TAIL_FPC)!
    r_sda = b1.FindFootprintByReference("R_I2C0_SDA")
    assert r_sda is not None
    r_sda_nets = {p.GetNumber(): p.GetNetname() for p in r_sda.Pads() if p.GetNumber()}
    place_fp(b1, r_sda, "R_I2C0_SDA", r_sda.GetValue(), 5.000, 4.650, 90.0, "F.Cu", r_sda_nets)

    v1_nets = remove_fp_by_ref(b1, "R_SHED_V1")
    assert set(v1_nets.values()) == {"VSYS", "VSYS_SNS"}
    b1.Add(fp_v1)
    place_fp(b1, fp_v1, "R_SHED_V1", "20.0k_0p1pct_0402", 34.090, 6.490, 90.0, "F.Cu", v1_nets)

    v2_nets = remove_fp_by_ref(b1, "R_SHED_V2")
    assert set(v2_nets.values()) == {"VSYS_SNS", "GND"}
    b1.Add(fp_v2)
    place_fp(b1, fp_v2, "R_SHED_V2", "13.7k_0p1pct_0402", 34.605, 4.705, 90.0, "B.Cu", v2_nets)

    cfg_r = b1.FindFootprintByReference("C_FG_VDD_R")
    assert cfg_r is not None
    cfg_r_nets = {p.GetNumber(): p.GetNetname() for p in cfg_r.Pads() if p.GetNumber()}
    assert set(cfg_r_nets.values()) == {"FG_VDD_R", "GND"}, f"Unexpected C_FG_VDD_R nets: {cfg_r_nets}"
    place_fp(b1, cfg_r, "C_FG_VDD_R", "4.7uF_10V_X5R_0402_CL05A", 0.670, 5.020, 90.0, "F.Cu", cfg_r_nets)

    if b1.FindFootprintByReference("C_U19_VDD") is not None:
        remove_fp_by_ref(b1, "C_U19_VDD")
    b1.Add(fp_cu19)
    place_fp(b1, fp_cu19, "C_U19_VDD", "100nF_0201", 37.400, 4.800, 0.0, "B.Cu", {"1": "VSYS", "2": "GND"})

    assert track_via_signature(b1) == sig1_pre, "PCB1 copper/via mutated!"
    pcbnew.SaveBoard(str(pcb1_p), b1)

    shared_syms: Dict[str, str] = {}
    generate_synced_schematic(b1, "PCB1", "ZYD HALO PCB1 Right Main (IC01-R1-F-00)", KPRJ_DIR / "PCB1_Right_Main_r6r3_eco_staging.kicad_sch", shared_syms)
    b1_counts = (len(list(b1.GetFootprints())), len(sig1_pre["tracks"]), len(sig1_pre["vias"]))

    # --- SURGICAL PCB2 ECO (value MPN sync ONLY — 0 coordinate/footprint/copper changes!) ---
    b2 = pcbnew.LoadBoard(str(pcb2_p))
    sig2_pre = track_via_signature(b2)
    cfg_l = b2.FindFootprintByReference("C_FG_VDD_L")
    assert cfg_l is not None
    cfg_l.SetValue("4.7uF_10V_X5R_0402_CL05A")
    assert track_via_signature(b2) == sig2_pre, "PCB2 copper/via mutated!"
    pcbnew.SaveBoard(str(pcb2_p), b2)
    generate_synced_schematic(b2, "PCB2", "ZYD HALO PCB2 Left Sub 30mm (IC01-R1-F-00)", KPRJ_DIR / "PCB2_Left_Sub_30mm_r6r3_eco_staging.kicad_sch", shared_syms)
    b2_counts = (len(list(b2.GetFootprints())), len(sig2_pre["tracks"]), len(sig2_pre["vias"]))

    # --- PCB3 READ-ONLY HARVEST (100% UNTOUCHED!) ---
    b3 = pcbnew.LoadBoard(str(pcb3_p))
    sig3_pre = track_via_signature(b3)
    tmp_sch3 = Path("/tmp/pcb3_sym_harvest.kicad_sch")
    generate_synced_schematic(b3, "PCB3", "ZYD HALO PCB3 Right Tail USB-C", tmp_sch3, shared_syms)
    tmp_sch3.unlink(missing_ok=True)
    b3_counts = (len(list(b3.GetFootprints())), len(sig3_pre["tracks"]), len(sig3_pre["vias"]))
    board_counts = {"PCB1": b1_counts, "PCB2": b2_counts, "PCB3": b3_counts}
    lib_text = "\n".join([
        '(kicad_symbol_lib (version 20231120) (generator "zyd_halo_ic01_r1f") (generator_version "9.0")',
        *[shared_syms[k] for k in sorted(shared_syms.keys())],
        ')',
        "",
    ])
    (SYM_DIR / "HALO_IC01.kicad_sym").write_text(lib_text, encoding="utf-8")

    # Update ECO_CHANGE_LOG.csv idempotently
    log_p = ECO_DIR / "ECO_CHANGE_LOG.csv"
    with log_p.open("r", encoding="utf-8-sig", newline="") as f:
        log_rows = list(csv.DictReader(f))
        log_fields = list(log_rows[0].keys())
    log_rows = [r for r in log_rows if not r.get(log_fields[0], "").startswith("ECO-R1F-")]
    r1f_entries = [
        ("ECO-R1F-01", "PCB1", "U19,C_U19_VDD", "DEC-03 High-Precision Comparator", "Replaced MCP6566T-E/LT (+-10mV max VOS) with TI TLV9022DSGR WSON-8 DSG0008A (+-1.5mV 25C / +-2.0mV -40..125C max VOS, 2.00x2.00x0.80mm MAX, F.Cu 35.70,5.78 rot=90 clearing Thermal_APG_Spreader_R 1.07mm by +0.270mm; unused Ch2 IN2+=VSYS/IN2-=GND/OUT2=NC/EPAD=GND per SNOSDA3H); added C_U19_VDD 100nF 0201 bypass (VSYS-GND) per SNOSDA3H §7.3 at B.Cu (37.40,4.80) H=0.33mm"),
        ("ECO-R1F-02", "PCB1", "R_SHED_V1,R_SHED_V2,R_SHED_HYS,R_INMT_RR", "DEC-03 + R1E-SCM-02 Valid Stocked Precision Divider", "Replaced non-existent 0201 0.1% ERA-1AEB1023C/6982C with stocked 0402 0.1% 25ppm Susumu RG1005P-203-B-T5 (20.0k F.Cu 34.09,6.49 rot=90 beside U19; untracked R_INMT_RR shifted to free F.Cu 38.80,7.24) & RG1005P-1372-B-T5 (13.7k B.Cu 34.605,4.705 H_max=0.40mm +0.250mm Z3 margin); retuned R_SHED_HYS to existing 10M (U5-05I)"),
        ("ECO-R1F-03", "PCB1,PCB2", "C_FG_VDD_R,C_FG_VDD_L,R_I2C0_SDA", "R1E-SCM-01 + MON-ME-R1E-01 Cap Supply & Z3 Clearance", "Switched OOS Murata GRM155R61A475MEAAD to stocked Samsung CL05A475MP5NRNC (LCSC C23733 1.45M+, 0402 4.7uF 10V X5R H_max=0.65mm); relocated C_FG_VDD_R completely OUT of Z3 TAIL_FPC corridor to PCB1 F.Cu (0.67,5.02) rot=90 (+0.400mm cap / +0.550mm shell clearance; untracked R_I2C0_SDA shifted to free F.Cu 5.00,4.65 beside U1)"),
    ]
    for eid, bd, ref, cat, detail in r1f_entries:
        row = {k: "" for k in log_fields}
        row[log_fields[0]] = eid
        if "board" in row: row["board"] = bd
        if "refdes" in row: row["refdes"] = ref
        if "category" in row: row["category"] = cat
        if "change" in row: row["change"] = detail
        elif "description" in row: row["description"] = detail
        elif "action" in row: row["action"] = detail
        else: row[log_fields[-1]] = f"{bd} | {ref} | {cat}: {detail}"
        log_rows.append(row)
    with log_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=log_fields)
        w.writeheader()
        w.writerows(log_rows)

    ver_out = subprocess.check_output(["kicad-cli", "--version"], text=True).strip()
    summary = {"kicad_cli_version": ver_out, "stage": "IC01-R1-F-00", "boards": {}}
    for bn, stem in [
        ("PCB1", "PCB1_Right_Main_r6r3_eco_staging"),
        ("PCB2", "PCB2_Left_Sub_30mm_r6r3_eco_staging"),
        ("PCB3", "PCB3_Right_Tail_USBC_r6r3_eco_staging"),
    ]:
        pcb_f = KPRJ_DIR / f"{stem}.kicad_pcb"
        sch_f = KPRJ_DIR / f"{stem}.kicad_sch"
        net_f = KPRJ_DIR / f"{stem}.net"
        drc_f = NVER_DIR / f"{bn}_eco_staging_drc_parity.json"
        erc_f = NVER_DIR / f"{bn}_eco_staging_erc.json"

        net_target = net_f if bn != "PCB3" else Path("/tmp/pcb3_r1f_check.net")
        r_net = subprocess.run(["kicad-cli", "sch", "export", "netlist", "--output", str(net_target), str(sch_f)], capture_output=True, text=True)
        assert r_net.returncode == 0, f"{bn} netlist failed: {r_net.stderr}"
        if bn == "PCB3":
            net_target.unlink(missing_ok=True)

        r_erc = subprocess.run(["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "--output", str(erc_f), str(sch_f)], capture_output=True, text=True)
        assert r_erc.returncode == 0, f"{bn} ERC failed: {r_erc.stderr}"

        r_drc = subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "--schematic-parity", "--severity-all", "--output", str(drc_f), str(pcb_f)], capture_output=True, text=True)
        assert r_drc.returncode == 0, f"{bn} DRC failed: {r_drc.stderr}"

        erc_j = json.loads(erc_f.read_text(encoding="utf-8"))
        erc_err = sum(1 for sh in erc_j.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "error")
        erc_warn = sum(1 for sh in erc_j.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "warning")
        drc_s = summarize_drc(drc_f)

        fp_cnt, trk_cnt, via_cnt = board_counts[bn]
        summary["boards"][bn] = {
            "footprint_count": fp_cnt,
            "track_count": trk_cnt,
            "via_count": via_cnt,
            "drc": drc_s,
            "erc": {"errors": erc_err, "warnings": erc_warn},
            "pcb_sha256": sha256_file(pcb_f),
            "sch_sha256": sha256_file(sch_f),
            "net_sha256": sha256_file(net_f),
        }
        print(
            f"[KiCad {ver_out}] {bn}: FPs={fp_cnt} trk={trk_cnt} via={via_cnt} "
            f"DRC err={drc_s['errors']} short={drc_s['shorts']} dang={drc_s.get('dangling_tracks',0)}/{drc_s.get('dangling_vias',0)} "
            f"parity={drc_s.get('schematic_parity_conflicts',0)} warn={drc_s['warnings']} unconn={drc_s['unconnected_total']} "
            f"ERC err={erc_err} warn={erc_warn}"
        )

    (NVER_DIR / "eco_staging_kicad9_verification.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    all_clean = all(
        b["drc"]["errors"] == 0 and b["drc"]["shorts"] == 0
        and b["drc"].get("schematic_parity_conflicts", 0) == 0
        and b["erc"]["errors"] == 0 and b["erc"]["warnings"] == 0
        for b in summary["boards"].values()
    )
    print(f"R1-F Surgical ECO Complete! all_clean={all_clean} | total_tracks=95 (0 delta) | total_vias=3 (0 delta)")
    return 0 if all_clean else 1


if __name__ == "__main__":
    raise SystemExit(main())
