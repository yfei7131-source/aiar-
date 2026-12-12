#!/usr/bin/env python3
"""
ZYD HALO IC01-R1-H-00 (H00-B) — Native FreeCAD 1.1.3 Live-Footprint 3D B-Rep Audit
on the Isolated H00-B Candidate (345 footprints: 190 PCB1 + 139 PCB2 + 16 PCB3).
NEVER modifies formal eco_staging_candidate/!
"""
import json, os, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
ECO_SCRIPT = BASE.parent / "eco_staging_candidate" / "verify_r6r3_freecad.py"
ISO_DIR = BASE / "isolated_h00b_candidate"
ISO_KPRJ = ISO_DIR / "kicad_project"
ISO_NVER = ISO_DIR / "native_verification"
ISO_NVER.mkdir(parents=True, exist_ok=True)

# Dynamically patch ECO_DIR / KPRJ_DIR / OUT_DIR and add U38 REF35250YBHR (0.40mm MAX) height
src = ECO_SCRIPT.read_text(encoding="utf-8")
src = src.replace(
    'if "TLV9022" in u or "TLV9022" in val.upper() or (ref == "U19" and "WSON8" in u): return 0.80  # TI DSG0008A 0.80mm MAX!',
    'if "REF35250" in u or ref == "U38": return 0.40  # TI REF35250YBHR 4-DSBGA YBH0004 0.40mm MAX!\n'
    '    if "TLV9022" in u or "TLV9022" in val.upper() or (ref == "U19" and "WSON8" in u): return 0.80  # TI DSG0008A 0.80mm MAX!'
)
src = src.replace(
    'ECO_DIR = Path("/mnt/d/AI-AR眼镜/产品设计/AI眼镜/aiar_master_r5r6r3/engineering/master_r5_r6_r3/eco_staging_candidate")',
    f'ECO_DIR = Path("{ISO_DIR.as_posix()}")'
)
src = src.replace(
    'ECO_DIR = Path(r"d:\\AI-AR眼镜\\产品设计\\AI眼镜\\aiar_master_r5r6r3\\engineering\\master_r5_r6_r3\\eco_staging_candidate")',
    f'ECO_DIR = Path(r"{str(ISO_DIR)}")'
)
src = src.replace(
    '"stage": "IC01_R1_F_LIVE_FOOTPRINT_3D_BREP_AUDIT",',
    '"stage": "IC01_R1_H_H00B_ISOLATED_CANDIDATE_3D_BREP_AUDIT",'
)
src = src.replace(
    '"governance_status": "NOT FROZEN / NOT FOR FAB",',
    '"governance_status": "ISOLATED_H00B_CANDIDATE_NOT_FROZEN_NOT_FOR_FAB_PENDING_SECONDARY_APPROVAL",'
)
src = src.replace(
    'out_json = OUT_DIR / "freecad_r6r3_eco_staging_audit.json"',
    'out_json = OUT_DIR / "H00B_ISOLATED_FREECAD_AUDIT.json"'
)
src = src.replace(
    'step_path = OUT_DIR / "HALO_R6R3_ECO_Staging_Assembly.step"',
    'step_path = OUT_DIR / "HALO_H00B_Isolated_Candidate_Assembly.step"'
)

exec(compile(src, str(ECO_SCRIPT), "exec"), {"__name__": "__main__", "__file__": str(__file__)})
