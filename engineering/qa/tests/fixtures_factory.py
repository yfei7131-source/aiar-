"""Deterministic test fixture builders for normal and fault-injected ZYD HALO QA-01 test cases."""
from __future__ import annotations

import json
import sqlite3
import zipfile
from pathlib import Path
from typing import Optional

CLEAN_SCH_TEMPLATE = """(kicad_sch (version 20231120) (generator "qa_test_fixture") (generator_version "9.0")
  (uuid "11111111-1111-4111-8111-111111111111")
  (paper "A4")
  (title_block (title "Clean Power Block"))
  (lib_symbols
    (symbol "HALO_R6R1:TLV3201_CLEAN" (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 5.08 0))
      (property "Value" "TLV3201AIDCKR" (at 0 -5.08 0))
      (property "Footprint" "HALO_R6R1:TLV3201AIDCKR_SC70_5" (at 0 0 0))
      (symbol "TLV3201_CLEAN_1_1"
        (pin output line (at -10.16 2.54 0) (length 2.54) (name "OUT") (number "1"))
        (pin power_in line (at -10.16 0.00 0) (length 2.54) (name "GND") (number "2"))
        (pin input line (at -10.16 -2.54 0) (length 2.54) (name "IN+") (number "3"))
        (pin input line (at 10.16 2.54 180) (length 2.54) (name "IN-") (number "4"))
        (pin power_in line (at 10.16 0.00 180) (length 2.54) (name "VCC") (number "5"))
      )
    )
    (symbol "HALO_R6R1:R_0201" (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 0 2.54 0))
      (property "Value" "100k" (at 0 -2.54 0))
      (property "Footprint" "HALO_R6R1:PASSIVE_0201" (at 0 0 0))
      (symbol "R_0201_1_1"
        (pin passive line (at -5.08 0 0) (length 2.54) (name "1") (number "1"))
        (pin passive line (at 5.08 0 180) (length 2.54) (name "2") (number "2"))
      )
    )
  )
  (symbol (lib_id "HALO_R6R1:TLV3201_CLEAN") (at 50.80 50.80 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no)
    (uuid "22222222-2222-4222-8222-222222222222")
    (property "Reference" "U15" (at 50.80 45.72 0))
    (property "Value" "TLV3201AIDCKR" (at 50.80 55.88 0))
    (property "Footprint" "HALO_R6R1:TLV3201AIDCKR_SC70_5" (at 50.80 50.80 0))
    (pin "1" (uuid "a1")) (pin "2" (uuid "a2")) (pin "3" (uuid "a3")) (pin "4" (uuid "a4")) (pin "5" (uuid "a5"))
  )
  (symbol (lib_id "HALO_R6R1:R_0201") (at 25.40 48.26 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no)
    (uuid "33333333-3333-4333-8333-333333333333")
    (property "Reference" "R1" (at 25.40 45.72 0))
    (property "Value" "100k" (at 25.40 50.80 0))
    (property "Footprint" "HALO_R6R1:PASSIVE_0201" (at 25.40 48.26 0))
    (pin "1" (uuid "b1")) (pin "2" (uuid "b2"))
  )
  (symbol (lib_id "HALO_R6R1:R_0201") (at 81.28 48.26 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no)
    (uuid "44444444-4444-4444-8444-444444444444")
    (property "Reference" "R2" (at 81.28 45.72 0))
    (property "Value" "150k" (at 81.28 50.80 0))
    (property "Footprint" "HALO_R6R1:PASSIVE_0201" (at 81.28 48.26 0))
    (pin "1" (uuid "c1")) (pin "2" (uuid "c2"))
  )
  (wire (pts (xy 40.64 48.26) (xy 30.48 48.26)) (uuid "w1"))
  (wire (pts (xy 20.32 48.26) (xy 15.24 48.26)) (uuid "w2"))
  (wire (pts (xy 40.64 50.80) (xy 35.56 50.80)) (uuid "w3"))
  (wire (pts (xy 40.64 53.34) (xy 35.56 53.34)) (uuid "w4"))
  (wire (pts (xy 60.96 48.26) (xy 76.20 48.26)) (uuid "w5"))
  (wire (pts (xy 86.36 48.26) (xy 91.44 48.26)) (uuid "w6"))
  (wire (pts (xy 60.96 50.80) (xy 66.04 50.80)) (uuid "w7"))
  (label "CMP_OUT_RB" (at 35.56 48.26 0) (uuid "l1"))
  (label "GND" (at 15.24 48.26 0) (uuid "l2"))
  (label "GND" (at 35.56 50.80 0) (uuid "l3"))
  (label "CMP_INP_RB" (at 35.56 53.34 0) (uuid "l4"))
  (global_label "CMP_INP_RB" (at 35.56 53.34 0) (uuid "l4g"))
  (label "CMP_INM_RB" (at 68.58 48.26 0) (uuid "l5"))
  (label "VCC_CMP_RB" (at 91.44 48.26 0) (uuid "l6"))
  (label "VCC_CMP_RB" (at 66.04 50.80 0) (uuid "l7"))
)
"""

CLEAN_PCB_TEMPLATE = """(kicad_pcb (version 20240108) (generator "qa_test_fixture")
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
  )
  (net 0 "")
  (net 1 "CMP_OUT_RB")
  (net 2 "GND")
  (net 3 "CMP_INP_RB")
  (net 4 "CMP_INM_RB")
  (net 5 "VCC_CMP_RB")
  (gr_rect (start 0 0) (end 20 10) (layer "Edge.Cuts"))
  (footprint "HALO_R6R1:TLV3201AIDCKR_SC70_5" (layer "F.Cu") (at 10 5 0) (uuid "fp1")
    (property "Reference" "U15" (at 0 0 0))
    (property "Value" "TLV3201AIDCKR" (at 0 1 0))
    (pad "1" smd rect (at -1 -1) (size 0.4 0.4) (layers "F.Cu") (net 1 "CMP_OUT_RB"))
    (pad "2" smd rect (at -1 0) (size 0.4 0.4) (layers "F.Cu") (net 2 "GND"))
    (pad "3" smd rect (at -1 1) (size 0.4 0.4) (layers "F.Cu") (net 3 "CMP_INP_RB"))
    (pad "4" smd rect (at 1 -1) (size 0.4 0.4) (layers "F.Cu") (net 4 "CMP_INM_RB"))
    (pad "5" smd rect (at 1 1) (size 0.4 0.4) (layers "F.Cu") (net 5 "VCC_CMP_RB"))
  )
  (footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 5 5 0) (uuid "fp2")
    (property "Reference" "R1" (at 0 0 0))
    (property "Value" "100k" (at 0 1 0))
    (pad "1" smd rect (at -0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 2 "GND"))
    (pad "2" smd rect (at 0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 1 "CMP_OUT_RB"))
  )
  (footprint "HALO_R6R1:PASSIVE_0201" (layer "F.Cu") (at 15 5 0) (uuid "fp3")
    (property "Reference" "R2" (at 0 0 0))
    (property "Value" "150k" (at 0 1 0))
    (pad "1" smd rect (at -0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 4 "CMP_INM_RB"))
    (pad "2" smd rect (at 0.3 0) (size 0.3 0.3) (layers "F.Cu") (net 5 "VCC_CMP_RB"))
  )
  (segment (start 5.3 5.0) (end 9.0 4.0) (width 0.12) (layer "F.Cu") (net 1) (uuid "s1"))
  (segment (start 4.7 5.0) (end 9.0 5.0) (width 0.15) (layer "F.Cu") (net 2) (uuid "s2"))
  (segment (start 11.0 4.0) (end 14.7 5.0) (width 0.12) (layer "F.Cu") (net 4) (uuid "s3"))
  (segment (start 11.0 6.0) (end 15.3 5.0) (width 0.20) (layer "F.Cu") (net 5) (uuid "s4"))
  (via (at 7.0 5.0) (size 0.35) (drill 0.20) (layers "F.Cu" "B.Cu") (net 2) (uuid "v1"))
)
"""

CLEAN_DRU_TEMPLATE = """(version 1)
(rule "BASE_HDI"
  (constraint clearance (min 0.09mm))
  (constraint track_width (min 0.09mm))
  (constraint hole_to_hole (min 0.25mm))
)
(rule "PWR_VCC_CMP"
  (condition "A.NetName == 'VCC_CMP_RB'")
  (constraint track_width (min 0.18mm))
  (constraint clearance (min 0.15mm))
)
"""

CLEAN_PRO_DICT = {
    "board": {
        "design_settings": {
            "rules": {
                "min_clearance": 0.09,
                "min_copper_edge_clearance": 0.20,
                "min_hole_clearance": 0.20,
                "min_hole_to_hole": 0.25,
                "min_silk_clearance": 0.10,
                "min_through_hole_diameter": 0.20,
                "min_track_width": 0.09,
                "min_via_annular_width": 0.075,
                "min_via_diameter": 0.35,
            },
            "rule_severities": {
                "clearance": "error",
                "hole_clearance": "error",
                "track_width": "error",
            },
        }
    },
    "net_settings": {
        "classes": [
            {
                "name": "Default",
                "clearance": 0.09,
                "track_width": 0.12,
                "via_diameter": 0.35,
                "via_drill": 0.20,
            }
        ]
    },
}

CLEAN_FLAT_BOM = """RefDes,MPN,Footprint,Qty
U15,TLV3201AIDCKR,HALO_R6R1:TLV3201AIDCKR_SC70_5,1
R1,RC0201FR-07100KL,HALO_R6R1:PASSIVE_0201,1
R2,ERA-1AEB154C,HALO_R6R1:PASSIVE_0201,1
"""

CLEAN_SPICE_LIB = """* Clean Power Lib
.subckt TLV3201_R6R1 inp inn out vcc gnd
R1 inp inn 1Meg
.ends TLV3201_R6R1
"""

CLEAN_SPICE_TB3 = """* TB3 Baseline
V_BAT n_oc 0 DC 4.35
R_LD0 vout 0 200
V_SW1 c1 0 PWL(0 0 1.99m 0 2.01m 5 14m 5)
S_LD1 vout n_r1 c1 0 SW_LD
R_LD1 n_r1 0 58
.tran 2u 14m 0 5u
.control
meas tran vout_rec avg v(vout) from=10m to=14m
meas tran i_ss_ovl avg i(V_BAT) from=5.5m to=7.8m
.endc
.end
"""


def write_clean_board_suite(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    sch = root / "BoardA.kicad_sch"
    pcb = root / "BoardA.kicad_pcb"
    dru = root / "BoardA.kicad_dru"
    pro = root / "BoardA.kicad_pro"
    bom = root / "BoardA_bom.csv"
    lib = root / "power.lib"
    tb3 = root / "tb3.cir"
    sch.write_text(CLEAN_SCH_TEMPLATE, encoding="utf-8")
    pcb.write_text(CLEAN_PCB_TEMPLATE, encoding="utf-8")
    dru.write_text(CLEAN_DRU_TEMPLATE, encoding="utf-8")
    pro.write_text(json.dumps(CLEAN_PRO_DICT, indent=2), encoding="utf-8")
    bom.write_text(CLEAN_FLAT_BOM, encoding="utf-8")
    lib.write_text(CLEAN_SPICE_LIB, encoding="utf-8")
    tb3.write_text(CLEAN_SPICE_TB3, encoding="utf-8")
    return {"sch": sch, "pcb": pcb, "dru": dru, "pro": pro, "bom": bom, "lib": lib, "tb3": tb3}


def write_clean_native_outputs(base_dir: Path) -> dict:
    kicad_dir = base_dir / "kicad"
    spice_dir = base_dir / "spice"
    cad_dir = base_dir / "freecad"
    for d in (kicad_dir, spice_dir, cad_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Clean KiCad DRC/ERC + probes
    for b in ("PCB1_Right_Main_r6r1", "PCB2_Left_Sub_30mm_r6r1", "PCB3_Right_Tail_USBC_r6r1"):
        (kicad_dir / f"{b}_drc.json").write_text(
            json.dumps(
                {
                    "kicad_version": "9.0.9",
                    "source": f"{b}.kicad_pcb",
                    "violations": [],
                    "unconnected_items": [],
                    "schematic_parity": [],
                }
            ),
            encoding="utf-8",
        )
        (kicad_dir / f"{b}_erc.json").write_text(
            json.dumps({"kicad_version": "9.0.9", "sheets": [{"path": "/", "violations": []}]}),
            encoding="utf-8",
        )
    (kicad_dir / "hdi_probe_positive_drc.json").write_text(
        json.dumps({"kicad_version": "9.0.9", "violations": [], "unconnected_items": []}),
        encoding="utf-8",
    )
    (kicad_dir / "hdi_probe_negative_drc.json").write_text(
        json.dumps(
            {
                "kicad_version": "9.0.9",
                "violations": [
                    {"type": "track_width", "severity": "error", "description": "Track width < 0.1800 mm (HALO_HDI_PWR_BUS_WIDTH)"},
                    {"type": "clearance", "severity": "error", "description": "Clearance < 0.1500 mm (HALO_HDI_PWR_BUS_CLEARANCE)"},
                    {"type": "clearance", "severity": "error", "description": "Clearance < 0.1200 mm (HALO_HDI_RF_CLEARANCE)"},
                    {"type": "via_diameter", "severity": "error", "description": "Via diameter < 0.35 mm"},
                    {"type": "drill_out_of_range", "severity": "error", "description": "Drill < 0.20 mm"},
                ],
                "unconnected_items": [],
            }
        ),
        encoding="utf-8",
    )
    (kicad_dir / "iso_pwr_probe_with_dru_drc.json").write_text(
        json.dumps(
            {
                "kicad_version": "9.0.9",
                "violations": [
                    {"type": "track_width", "severity": "error", "description": "HALO_HDI_PWR_BUS_WIDTH 0.1800 mm"},
                    {"type": "clearance", "severity": "error", "description": "HALO_HDI_PWR_BUS_CLEARANCE 0.1500 mm"},
                ],
                "unconnected_items": [],
            }
        ),
        encoding="utf-8",
    )
    (kicad_dir / "iso_pwr_probe_no_dru_drc.json").write_text(
        json.dumps({"kicad_version": "9.0.9", "violations": [], "unconnected_items": []}),
        encoding="utf-8",
    )

    # Clean ngspice logs & wrdata
    (spice_dir / "tb1_r6r1_repeated_hotswap.log").write_text(
        "No. of Data Rows : 100\nvbus_min = 3.58\nirr_max = 0.058\nilr_max = 0.065\nirb_min = 0.001\nilb_min = 0.001\nngspice-42 done\n",
        encoding="utf-8",
    )
    (spice_dir / "tb3a_r6r1_exact_r5r5_stimulus.log").write_text(
        "No. of Data Rows : 100\nvout_rec = 2.71\nngspice-42 done\n",
        encoding="utf-8",
    )
    (spice_dir / "tb3b_r6r1_overload_and_true_recovery.log").write_text(
        "No. of Data Rows : 100\ni_pk_step = 0.094\ni_ss_ovl = 0.058\np_pass_ovl = 0.208\nvout_rec = 4.18\ni_pk_rec = 0.058\nngspice-42 done\n",
        encoding="utf-8",
    )
    wf_lines = ["time i_bat"] + [f"{5.5e-3 + i * 1e-4:.6e} {0.058 + (1e-6 if i % 2 else -1e-6):.6e}" for i in range(20)]
    (spice_dir / "tb3b_r6r1_overload_and_true_recovery.txt").write_text("\n".join(wf_lines) + "\n", encoding="utf-8")
    (spice_dir / "tb5_r6r1_lowsoc_power_balanced.log").write_text(
        "No. of Data Rows : 524\nvbus_min = 3.15\nv3v3_min = 3.10\nv1v8_min = 1.79\ne_in_tot = 2.654e-3\ne_out_tot = 2.377e-3\ne_loss_tot = 2.81e-4\ne_sto_start = 1.423e-3\ne_sto_end = 1.419e-3\nngspice-42 done\n",
        encoding="utf-8",
    )
    (spice_dir / "tb5_r6r1_lowsoc_legacy_inductor_sens.log").write_text(
        "No. of Data Rows : 500\nv3v3_min = 3.05\nngspice-42 done\n",
        encoding="utf-8",
    )
    (spice_dir / "tb6_r6r1_reverse_quantified.log").write_text(
        "No. of Data Rows : 200\ni_rev_pk = -0.0015\nq_rev_coulomb = 2.4e-10\ni_rev_ss = 1.8e-6\nngspice-42 done\n",
        encoding="utf-8",
    )
    all4 = ["No. of Data Rows : 200"]
    for br in ("rb", "lb", "rr", "lr", "wc"):
        all4.extend([f"i_rev_pk_{br} = -0.002", f"q_rev_{br} = 1e-9", f"i_rev_ss_{br} = 2e-6"])
    all4.append("ngspice-42 done")
    (spice_dir / "tb6_r6r1_reverse_all4_branches.log").write_text("\n".join(all4) + "\n", encoding="utf-8")
    (spice_dir / "mod1_ideal_diode_polarity_and_failsafe.log").write_text(
        "No. of Data Rows : 100\nvcc_min = 3.05\ncm_margin_p = 0.11\nngspice-42 done\n",
        encoding="utf-8",
    )
    (spice_dir / "mod2_hotswap_cboot330p_clamp.log").write_text("No. of Data Rows : 50\nngspice-42 done\n", encoding="utf-8")
    (spice_dir / "mod3_buck_ldo_power_balance.log").write_text("No. of Data Rows : 50\nngspice-42 done\n", encoding="utf-8")

    # Clean FreeCAD JSON
    (cad_dir / "freecad_r6r1_full90_report.json").write_text(
        json.dumps(
            {
                "freecad_version": "1.1.3",
                "total_internal_vs_shell_pairs_checked": 90,
                "excluded_pairs": 0,
                "total_internal_vs_internal_pairs_checked": 153,
                "r6r1_power_block_envelopes_checked": 4,
                "internal_vs_internal_collisions": 0,
                "internal_vs_shell_wall_collisions": 0,
                "r6r1_power_envelope_protrusions": 0,
                "step_size_bytes": 220042,
                "verdict": "PASS_FULL90_AND_R6R1_PWR_ZERO_COLLISION",
            }
        ),
        encoding="utf-8",
    )
    return {"kicad": kicad_dir, "spice": spice_dir, "cad": cad_dir}


def write_jlceda_v3_artifacts(root: Path, fault_missing_pcb_comp: bool = False) -> dict:
    """Generate native EasyEDA Pro V3 log artifacts (.epro2 ZIP, .eprj3 dir, .eprj2 SQLite)."""
    sch_log = "\n".join(
        [
            '{"type":"DOCTYPE","id":"doc_sch","ticket":1}||{"docType":"SCH_PAGE"}|',
            '{"type":"COMPONENT","id":"c1","ticket":1}||{"designator":"U1","value":"TLV3201","footprint":"SC70-5","pins":{"1":{"net":"OUT","type":"output"},"2":{"net":"GND","type":"power_in"}}}|',
            '{"type":"COMPONENT","id":"c2","ticket":1}||{"designator":"R1","value":"100k","footprint":"0201","pins":{"1":{"net":"OUT","type":"passive"},"2":{"net":"GND","type":"passive"}}}|',
            # Deleted obsolete component via ticket=2 and empty payload (eventual consistency test!)
            '{"type":"COMPONENT","id":"c_del","ticket":1}||{"designator":"U_OLD","value":"OLD"}|',
            '{"type":"COMPONENT","id":"c_del","ticket":2}||""|',
            '{"type":"WIRE","id":"w1","ticket":1}||{"net":"OUT"}|',
            '{"type":"NETLABEL","id":"l1","ticket":1}||{"net":"GND","connected":true}|',
        ]
    )
    pcb_lines = [
        '{"type":"DOCTYPE","id":"doc_pcb","ticket":1}||{"docType":"PCB"}|',
        '{"type":"COMPONENT","id":"p1","ticket":1}||{"designator":"U1","value":"TLV3201","footprint":"SC70-5"}|',
        '{"type":"PAD","id":"pad1","ticket":1}||{"componentId":"p1","number":"1","net":"OUT"}|',
        '{"type":"PAD","id":"pad2","ticket":1}||{"componentId":"p1","number":"2","net":"GND"}|',
    ]
    if not fault_missing_pcb_comp:
        pcb_lines.extend(
            [
                '{"type":"COMPONENT","id":"p2","ticket":1}||{"designator":"R1","value":"100k","footprint":"0201"}|',
                '{"type":"PAD","id":"pad3","ticket":1}||{"componentId":"p2","number":"1","net":"OUT"}|',
                '{"type":"PAD","id":"pad4","ticket":1}||{"componentId":"p2","number":"2","net":"GND"}|',
            ]
        )
    pcb_lines.extend(
        [
            '{"type":"TRACK","id":"t1","ticket":1}||{"net":"OUT"}|',
            '{"type":"TRACK","id":"t2","ticket":1}||{"net":"GND"}|',
            '{"type":"VIA","id":"v1","ticket":1}||{"net":"GND"}|',
        ]
    )
    pcb_log = "\n".join(pcb_lines)

    # 1. .eprj3 unpacked directory
    eprj3 = root / "sample.eprj3"
    eprj3.mkdir(parents=True, exist_ok=True)
    (eprj3 / "sheet1.esch").write_text(sch_log, encoding="utf-8")
    (eprj3 / "board.epcb").write_text(pcb_log, encoding="utf-8")

    # 2. .epro2 ZIP archive
    epro2 = root / "sample.epro2"
    with zipfile.ZipFile(epro2, "w") as zf:
        zf.writestr("SHEET/sheet1.esch", sch_log)
        zf.writestr("PCB/board.epcb", pcb_log)

    # 3. .eprj2 SQLite database
    eprj2 = root / "sample.eprj2"
    if eprj2.exists():
        eprj2.unlink()
    conn = sqlite3.connect(str(eprj2))
    conn.execute("CREATE TABLE documents (id TEXT PRIMARY KEY, content TEXT)")
    conn.execute("INSERT INTO documents VALUES ('sch1', ?)", (sch_log,))
    conn.execute("INSERT INTO documents VALUES ('pcb1', ?)", (pcb_log,))
    conn.commit()
    conn.close()

    return {"eprj3": eprj3, "epro2": epro2, "eprj2": eprj2}
