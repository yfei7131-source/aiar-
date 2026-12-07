#!/usr/bin/env python3
"""T05 Platform A (KiCad 9.0.9 CLI + pcbnew) + T06 ngspice-42 identical minimal benchmark (HALO_AB_BENCH_V1)."""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import time
import zipfile

OUT_DIR = pathlib.Path("/mnt/c/Users/Admin（无密码）/.gemini/antigravity/brain/001a7b63-ac6e-4410-ad57-506c6b45994e/scratch/eda04_t05_ab/platform_a_kicad9")


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_step(cmd: list[str], cwd: pathlib.Path | None = None) -> dict:
    t0 = time.time()
    cp = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=60)
    return {
        "cmd": " ".join(cmd),
        "rc": cp.returncode,
        "elapsed_s": round(time.time() - t0, 3),
        "stdout_head": cp.stdout.strip()[:400],
        "stderr_head": cp.stderr.strip()[:400],
    }


def main() -> int:
    import pcbnew

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR, ignore_errors=True)
    OUT_DIR.mkdir(parents=True)
    t_total_0 = time.time()
    cli_calls = []

    stem = "halo_ab_bench_v1"
    pro_p = OUT_DIR / f"{stem}.kicad_pro"
    sch_p = OUT_DIR / f"{stem}.kicad_sch"
    pcb_p = OUT_DIR / f"{stem}.kicad_pcb"

    # 1. Write minimal project + valid KiCad 9 schematic (6 components: U1, R1, R2, C1, C2, J1; 4 nets)
    pro_doc = {
        "board": {
            "design_settings": {
                "rules": {
                    "min_clearance": 0.127,
                    "min_track_width": 0.127,
                    "min_via_annular_width": 0.1,
                    "min_via_diameter": 0.5,
                    "min_through_hole_diameter": 0.25,
                }
            }
        },
        "meta": {"filename": f"{stem}.kicad_pro", "version": 3},
        "schematic": {"meta": {"version": 1}},
    }
    pro_p.write_text(json.dumps(pro_doc, indent=2) + "\n", encoding="utf-8")

    sch_txt = """(kicad_sch
  (version 20250114)
  (generator "eeschema")
  (generator_version "9.0")
  (uuid "10000000-0000-4000-8000-000000000001")
  (paper "A4")
  (lib_symbols
    (symbol "Device:R"
      (pin_numbers (hide yes)) (pin_names (offset 0))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 2.032 0 90) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 0 90) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at -1.778 0 90) (effects (font (size 1.27 1.27)) (hide yes)))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (symbol "R_0_1" (rectangle (start -1.016 -2.54) (end 1.016 2.54) (stroke (width 0.254) (type default)) (fill (type none))))
      (symbol "R_1_1"
        (pin passive line (at 0 3.81 270) (length 1.27) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -3.81 90) (length 1.27) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
    (symbol "Device:C"
      (pin_numbers (hide yes)) (pin_names (offset 0.254))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "C" (at 0.635 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "C" (at 0.635 -2.54 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (symbol "C_0_1"
        (polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
        (polyline (pts (xy -2.032 0.762) (xy 2.032 0.762)) (stroke (width 0.508) (type default)) (fill (type none)))
      )
      (symbol "C_1_1"
        (pin passive line (at 0 3.81 270) (length 2.794) (name "~" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -3.81 90) (length 2.794) (name "~" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
    (symbol "Reg:LDO3"
      (pin_names (offset 0.508))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 5.08 0) (effects (font (size 1.27 1.27))))
      (property "Value" "LDO_3V3" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (symbol "LDO3_0_1" (rectangle (start -5.08 -3.81) (end 5.08 3.81) (stroke (width 0.254) (type default)) (fill (type background))))
      (symbol "LDO3_1_1"
        (pin passive line (at -7.62 1.27 0) (length 2.54) (name "VI" (effects (font (size 1.27 1.27)))) (number "3" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 7.62 1.27 180) (length 2.54) (name "VO" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 0 -6.35 90) (length 2.54) (name "GND" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
      )
    )
    (symbol "Conn:HDR2"
      (pin_names (offset 0.508))
      (exclude_from_sim no) (in_bom yes) (on_board yes)
      (property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.27 1.27))))
      (property "Value" "HDR_1x2" (at 0 -5.08 0) (effects (font (size 1.27 1.27))))
      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
      (symbol "HDR2_0_1" (rectangle (start -2.54 -3.81) (end 2.54 3.81) (stroke (width 0.254) (type default)) (fill (type background))))
      (symbol "HDR2_1_1"
        (pin passive line (at 5.08 1.27 180) (length 2.54) (name "P1" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))
        (pin passive line (at 5.08 -1.27 180) (length 2.54) (name "P2" (effects (font (size 1.27 1.27)))) (number "2" (effects (font (size 1.27 1.27)))))
      )
    )
  )
  (symbol (lib_id "Conn:HDR2") (at 60.96 80.01 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000001")
    (property "Reference" "J1" (at 60.96 74.93 0) (effects (font (size 1.27 1.27))))
    (property "Value" "HDR_1x2" (at 60.96 85.09 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Connector_PinHeader:PinHeader_1x02_P2.54mm" (at 60.96 80.01 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 60.96 80.01 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000001"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000002"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "J1") (unit 1))))
  )
  (symbol (lib_id "Device:C") (at 76.2 86.36 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000002")
    (property "Reference" "C1" (at 78.74 85.09 0) (effects (font (size 1.27 1.27))))
    (property "Value" "100nF" (at 78.74 87.63 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Capacitor_SMD:C_0201_0603Metric" (at 76.2 86.36 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 76.2 86.36 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000003"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000004"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "C1") (unit 1))))
  )
  (symbol (lib_id "Reg:LDO3") (at 96.52 80.01 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000003")
    (property "Reference" "U1" (at 96.52 74.93 0) (effects (font (size 1.27 1.27))))
    (property "Value" "LDO_3V3" (at 96.52 88.9 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Package_TO_SOT_SMD:SOT-23" (at 96.52 80.01 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 96.52 80.01 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000005"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000006"))
    (pin "3" (uuid "30000000-0000-4000-8000-000000000007"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "U1") (unit 1))))
  )
  (symbol (lib_id "Device:C") (at 114.3 86.36 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000004")
    (property "Reference" "C2" (at 116.84 85.09 0) (effects (font (size 1.27 1.27))))
    (property "Value" "100nF" (at 116.84 87.63 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Capacitor_SMD:C_0201_0603Metric" (at 114.3 86.36 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 114.3 86.36 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000008"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000009"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "C2") (unit 1))))
  )
  (symbol (lib_id "Device:R") (at 129.54 82.55 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000005")
    (property "Reference" "R1" (at 132.08 81.28 0) (effects (font (size 1.27 1.27))))
    (property "Value" "10k" (at 132.08 83.82 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Resistor_SMD:R_0402_1005Metric" (at 129.54 82.55 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 129.54 82.55 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000010"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000011"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "R1") (unit 1))))
  )
  (symbol (lib_id "Device:R") (at 129.54 92.71 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
    (uuid "20000000-0000-4000-8000-000000000006")
    (property "Reference" "R2" (at 132.08 91.44 0) (effects (font (size 1.27 1.27))))
    (property "Value" "10k" (at 132.08 93.98 0) (effects (font (size 1.27 1.27))))
    (property "Footprint" "Resistor_SMD:R_0402_1005Metric" (at 129.54 92.71 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (property "Datasheet" "~" (at 129.54 92.71 0) (effects (font (size 1.27 1.27)) (hide yes)))
    (pin "1" (uuid "30000000-0000-4000-8000-000000000012"))
    (pin "2" (uuid "30000000-0000-4000-8000-000000000013"))
    (instances (project "halo_ab_bench_v1" (path "/10000000-0000-4000-8000-000000000001" (reference "R2") (unit 1))))
  )
  (wire (pts (xy 66.04 78.74) (xy 71.12 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000001"))
  (wire (pts (xy 71.12 78.74) (xy 76.2 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000011"))
  (wire (pts (xy 76.2 78.74) (xy 88.9 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000012"))
  (wire (pts (xy 76.2 78.74) (xy 76.2 82.55)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000002"))
  (wire (pts (xy 104.14 78.74) (xy 109.22 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000003"))
  (wire (pts (xy 109.22 78.74) (xy 114.3 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000013"))
  (wire (pts (xy 114.3 78.74) (xy 129.54 78.74)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000014"))
  (wire (pts (xy 114.3 78.74) (xy 114.3 82.55)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000004"))
  (wire (pts (xy 129.54 86.36) (xy 129.54 87.63)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000005"))
  (wire (pts (xy 129.54 87.63) (xy 129.54 88.9)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000015"))
  (wire (pts (xy 66.04 81.28) (xy 66.04 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000006"))
  (wire (pts (xy 66.04 96.52) (xy 76.2 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000007"))
  (wire (pts (xy 76.2 96.52) (xy 86.36 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000016"))
  (wire (pts (xy 86.36 96.52) (xy 96.52 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000017"))
  (wire (pts (xy 96.52 96.52) (xy 114.3 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000018"))
  (wire (pts (xy 114.3 96.52) (xy 129.54 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000019"))
  (wire (pts (xy 76.2 90.17) (xy 76.2 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000008"))
  (wire (pts (xy 96.52 86.36) (xy 96.52 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000009"))
  (wire (pts (xy 114.3 90.17) (xy 114.3 96.52)) (stroke (width 0) (type default)) (uuid "40000000-0000-4000-8000-000000000010"))
  (junction (at 76.2 78.74) (diameter 0) (color 0 0 0 0) (uuid "41000000-0000-4000-8000-000000000001"))
  (junction (at 114.3 78.74) (diameter 0) (color 0 0 0 0) (uuid "41000000-0000-4000-8000-000000000002"))
  (junction (at 76.2 96.52) (diameter 0) (color 0 0 0 0) (uuid "41000000-0000-4000-8000-000000000003"))
  (junction (at 96.52 96.52) (diameter 0) (color 0 0 0 0) (uuid "41000000-0000-4000-8000-000000000004"))
  (junction (at 114.3 96.52) (diameter 0) (color 0 0 0 0) (uuid "41000000-0000-4000-8000-000000000005"))
  (label "VCC_5V" (at 71.12 78.74 0) (effects (font (size 1.27 1.27))) (uuid "50000000-0000-4000-8000-000000000001"))
  (label "V_3V3" (at 109.22 78.74 0) (effects (font (size 1.27 1.27))) (uuid "50000000-0000-4000-8000-000000000002"))
  (label "V_FB" (at 129.54 87.63 0) (effects (font (size 1.27 1.27))) (uuid "50000000-0000-4000-8000-000000000003"))
  (label "GND" (at 86.36 96.52 0) (effects (font (size 1.27 1.27))) (uuid "50000000-0000-4000-8000-000000000004"))
)
"""
    sch_p.write_text(sch_txt, encoding="utf-8", newline="\n")

    # 2. Build clean 2-layer 20.0 x 10.0 mm PCB via native pcbnew with 6 footprints, routed tracks + 2 regular TH vias
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    nets = {}
    for code, name in [(1, "VCC_5V"), (2, "V_3V3"), (3, "V_FB"), (4, "GND")]:
        ni = pcbnew.NETINFO_ITEM(board, name, code)
        board.Add(ni)
        nets[name] = ni

    # Board outline 20.0 x 10.0 mm at (0,0)..(20,10)
    pts = [(0, 0), (20, 0), (20, 10), (0, 10)]
    for i in range(4):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(pts[i][0]), pcbnew.FromMM(pts[i][1])))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(pts[(i + 1) % 4][0]), pcbnew.FromMM(pts[(i + 1) % 4][1])))
        seg.SetWidth(pcbnew.FromMM(0.15))
        board.Add(seg)

    def add_smd_pad(fp, num, dx, dy, w, h, net_name):
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PAD_SHAPE_RECT)
        rel = pcbnew.VECTOR2I(pcbnew.FromMM(dx), pcbnew.FromMM(dy))
        p.SetPosition(fp.GetPosition() + rel)
        p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(w), pcbnew.FromMM(h)))
        p.SetLayerSet(p.SMDMask())
        p.SetNet(nets[net_name])
        fp.Add(p)

    def add_th_pad(fp, num, dx, dy, drill, size, net_name):
        p = pcbnew.PAD(fp)
        p.SetNumber(num)
        p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        rel = pcbnew.VECTOR2I(pcbnew.FromMM(dx), pcbnew.FromMM(dy))
        p.SetPosition(fp.GetPosition() + rel)
        p.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(drill), pcbnew.FromMM(drill)))
        p.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
        p.SetLayerSet(p.PTHMask())
        p.SetNet(nets[net_name])
        fp.Add(p)

    def make_fp(ref, val, fpid, x, y, rot_deg=0.0):
        fp = pcbnew.FOOTPRINT(board)
        fp.SetReference(ref)
        fp.SetValue(val)
        lib, name = fpid.split(":", 1)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetLayer(pcbnew.F_Cu)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        board.Add(fp)
        if rot_deg:
            fp.SetOrientationDegrees(rot_deg)
        return fp

    # J1 (1x2 TH header at x=2.5, y=3.73 & 6.27)
    fp_j1 = make_fp("J1", "HDR_1x2", "Connector_PinHeader:PinHeader_1x02_P2.54mm", 2.5, 5.0)
    add_th_pad(fp_j1, "1", 0.0, -1.27, 0.9, 1.6, "VCC_5V")
    add_th_pad(fp_j1, "2", 0.0, 1.27, 0.9, 1.6, "GND")

    # C1 (0201 at x=6.0, y=5.0, rot=90 -> pad1 top y=4.71, pad2 bot y=5.29)
    fp_c1 = make_fp("C1", "100nF", "Capacitor_SMD:C_0201_0603Metric", 6.0, 5.0)
    add_smd_pad(fp_c1, "1", 0.0, -0.30, 0.30, 0.28, "VCC_5V")
    add_smd_pad(fp_c1, "2", 0.0, 0.30, 0.30, 0.28, "GND")

    # U1 (SOT-23-3 at x=10.0, y=5.0: pin3 VI=(-0.95,-1.1), pin2 VO=(+0.95,-1.1), pin1 GND=(0,+1.1))
    fp_u1 = make_fp("U1", "LDO_3V3", "Package_TO_SOT_SMD:SOT-23", 10.0, 5.0)
    add_smd_pad(fp_u1, "3", -0.95, -1.1, 0.6, 0.7, "VCC_5V")
    add_smd_pad(fp_u1, "2", 0.95, -1.1, 0.6, 0.7, "V_3V3")
    add_smd_pad(fp_u1, "1", 0.0, 1.1, 0.6, 0.7, "GND")

    # C2 (0201 at x=13.5, y=5.0)
    fp_c2 = make_fp("C2", "100nF", "Capacitor_SMD:C_0201_0603Metric", 13.5, 5.0)
    add_smd_pad(fp_c2, "1", 0.0, -0.30, 0.30, 0.28, "V_3V3")
    add_smd_pad(fp_c2, "2", 0.0, 0.30, 0.30, 0.28, "GND")

    # R1 (0402 at x=16.5, y=3.5)
    fp_r1 = make_fp("R1", "10k", "Resistor_SMD:R_0402_1005Metric", 16.5, 3.5)
    add_smd_pad(fp_r1, "1", -0.5, 0.0, 0.54, 0.60, "V_3V3")
    add_smd_pad(fp_r1, "2", 0.5, 0.0, 0.54, 0.60, "V_FB")

    # R2 (0402 at x=16.5, y=6.5)
    fp_r2 = make_fp("R2", "10k", "Resistor_SMD:R_0402_1005Metric", 16.5, 6.5)
    add_smd_pad(fp_r2, "1", 0.5, 0.0, 0.54, 0.60, "V_FB")
    add_smd_pad(fp_r2, "2", -0.5, 0.0, 0.54, 0.60, "GND")

    def add_track(x1, y1, x2, y2, width, layer, net_name):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
        tr.SetWidth(pcbnew.FromMM(width))
        tr.SetLayer(layer)
        tr.SetNet(nets[net_name])
        board.Add(tr)

    def add_via(x, y, drill, od, net_name):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        v.SetDrill(pcbnew.FromMM(drill))
        v.SetWidth(pcbnew.FromMM(od))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(nets[net_name])
        board.Add(v)

    # Route VCC_5V on F.Cu: J1.1(2.5,3.73) -> (6.0,3.73) -> C1.1(6.0,4.70) & (6.0,3.73)->(9.05,3.73)->U1.3(9.05,3.9)
    add_track(2.5, 3.73, 6.0, 3.73, 0.30, pcbnew.F_Cu, "VCC_5V")
    add_track(6.0, 3.73, 6.0, 4.70, 0.25, pcbnew.F_Cu, "VCC_5V")
    add_track(6.0, 3.73, 9.05, 3.73, 0.30, pcbnew.F_Cu, "VCC_5V")
    add_track(9.05, 3.73, 9.05, 3.90, 0.25, pcbnew.F_Cu, "VCC_5V")

    # Route V_3V3 on F.Cu: U1.2(10.95,3.90)->(13.5,3.90)->C2.1(13.5,4.70) & (13.5,3.90)->(16.0,3.90)->R1.1(16.0,3.50)
    add_track(10.95, 3.90, 13.5, 3.90, 0.30, pcbnew.F_Cu, "V_3V3")
    add_track(13.5, 3.90, 13.5, 4.70, 0.25, pcbnew.F_Cu, "V_3V3")
    add_track(13.5, 3.90, 16.0, 3.90, 0.25, pcbnew.F_Cu, "V_3V3")
    add_track(16.0, 3.90, 16.0, 3.50, 0.25, pcbnew.F_Cu, "V_3V3")

    # Route V_FB on F.Cu: R1.2(17.0,3.50)->R2.1(17.0,6.50)
    add_track(17.0, 3.50, 17.0, 6.50, 0.20, pcbnew.F_Cu, "V_FB")

    # Route GND via regular TH vias (drill=0.30, od=0.60) onto B.Cu return bus at y=8.0!
    add_track(2.5, 6.27, 2.5, 8.0, 0.30, pcbnew.B_Cu, "GND")
    add_track(2.5, 8.0, 16.0, 8.0, 0.30, pcbnew.B_Cu, "GND")
    for vx, py in [(6.0, 5.30), (10.0, 6.10), (13.5, 5.30), (16.0, 6.50)]:
        add_track(vx, py, vx, 8.0, 0.25, pcbnew.F_Cu, "GND")
        add_via(vx, 8.0, 0.30, 0.60, "GND")

    pcbnew.SaveBoard(str(pcb_p), board)

    # 3. Native CLI ERC, DRC, Netlist, BOM, Gerber, Drill, Position (CPL), STEP
    erc_p = OUT_DIR / "erc.json"
    cli_calls.append(run_step(["kicad-cli", "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_p), str(sch_p)]))
    net_p = OUT_DIR / f"{stem}.net"
    cli_calls.append(run_step(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr", "-o", str(net_p), str(sch_p)]))
    bom_p = OUT_DIR / f"{stem}_bom.csv"
    cli_calls.append(run_step(["kicad-cli", "sch", "export", "bom", "-o", str(bom_p), str(sch_p)]))

    drc_p = OUT_DIR / "drc.json"
    cli_calls.append(run_step(["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "-o", str(drc_p), str(pcb_p)]))

    gerb_dir = OUT_DIR / "gerber"
    gerb_dir.mkdir()
    cli_calls.append(run_step(["kicad-cli", "pcb", "export", "gerbers", "-o", str(gerb_dir), str(pcb_p)]))
    cli_calls.append(run_step(["kicad-cli", "pcb", "export", "drill", "-o", str(gerb_dir) + "/", str(pcb_p)]))
    gerb_zip = OUT_DIR / f"{stem}_gerber.zip"
    with zipfile.ZipFile(gerb_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(gerb_dir.iterdir()):
            if f.is_file():
                zf.write(f, f.name)

    cpl_p = OUT_DIR / f"{stem}_cpl.csv"
    cli_calls.append(run_step(["kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm", "-o", str(cpl_p), str(pcb_p)]))

    step_p = OUT_DIR / f"{stem}_kicad9.step"
    cli_calls.append(run_step(["kicad-cli", "pcb", "export", "step", "--subst-models", "--board-only", "-o", str(step_p), str(pcb_p)]))

    # 4. Reopen persistence verification
    b_reopen = pcbnew.LoadBoard(str(pcb_p))
    re_fps = len(list(b_reopen.GetFootprints()))
    re_tracks = sum(1 for t in b_reopen.GetTracks() if t.GetClass() in ("PCB_TRACK", "PCB_ARC"))
    re_vias = sum(1 for t in b_reopen.GetTracks() if t.GetClass() == "PCB_VIA")

    # 5. T06 ngspice-42 verification of the exact same circuit (VCC_5V=5V -> ideal 3.3V LDO + R1=10k/R2=10k + C1/C2=100nF)
    sp_p = OUT_DIR / f"{stem}.cir"
    sp_p.write_text(
        "* HALO_AB_BENCH_V1 ngspice-42 verification\n"
        "V5 VCC_5V 0 DC 5.0\n"
        "C1 VCC_5V 0 100n\n"
        "E_LDO V_3V3_INT 0 VALUE={min(3.3, max(0, V(VCC_5V)-0.15))}\n"
        "R_LDO V_3V3_INT V_3V3 0.1\n"
        "C2 V_3V3 0 100n\n"
        "R1 V_3V3 V_FB 10k\n"
        "R2 V_FB 0 10k\n"
        ".op\n"
        ".control\n"
        "op\n"
        "print v(vcc_5v) v(v_3v3) v(v_fb)\n"
        "quit\n"
        ".endc\n"
        ".end\n",
        encoding="utf-8", newline="\n",
    )
    ng_res = run_step(["ngspice", "-b", str(sp_p)])

    drc_doc = json.loads(drc_p.read_text(encoding="utf-8"))
    erc_doc = json.loads(erc_p.read_text(encoding="utf-8"))
    erc_viols = [v for sh in erc_doc.get("sheets", []) for v in sh.get("violations", [])]

    report = {
        "schema": "eda04_t05_platform_a_kicad9_v1",
        "platform": "KiCad 9.0.9 CLI + pcbnew (WSL2)",
        "total_elapsed_s": round(time.time() - t_total_0, 3),
        "cli_invocation_count": len(cli_calls),
        "manual_interventions": 0,
        "token_usage": "UNKNOWN",
        "all_cli_rc_zero": all(c["rc"] == 0 for c in cli_calls),
        "erc": {
            "errors": sum(1 for v in erc_viols if v.get("severity") == "error"),
            "warnings": sum(1 for v in erc_viols if v.get("severity") == "warning"),
        },
        "drc": {
            "errors": sum(1 for v in drc_doc.get("violations", []) if v.get("severity") == "error"),
            "warnings": sum(1 for v in drc_doc.get("violations", []) if v.get("severity") == "warning"),
            "unconnected": len(drc_doc.get("unconnected_items", [])),
            "violations": drc_doc.get("violations", []),
        },
        "reopen_verify": {"footprints": re_fps, "tracks": re_tracks, "vias": re_vias, "pcb_sha256": sha256_file(pcb_p)},
        "artifacts": {
            "gerber_zip_bytes": gerb_zip.stat().st_size,
            "bom_csv_bytes": bom_p.stat().st_size,
            "cpl_csv_bytes": cpl_p.stat().st_size,
            "netlist_bytes": net_p.stat().st_size,
            "step_bytes": step_p.stat().st_size,
            "step_path": str(step_p),
        },
        "ngspice42": ng_res,
        "cli_calls": cli_calls,
    }
    (OUT_DIR / "platform_a_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({
        "elapsed_s": report["total_elapsed_s"],
        "cli_calls": report["cli_invocation_count"],
        "all_rc_zero": report["all_cli_rc_zero"],
        "erc": report["erc"],
        "drc": {k: report["drc"][k] for k in ("errors", "warnings", "unconnected")},
        "reopen": report["reopen_verify"],
        "artifacts": report["artifacts"],
        "ngspice_out": ng_res["stdout_head"],
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
