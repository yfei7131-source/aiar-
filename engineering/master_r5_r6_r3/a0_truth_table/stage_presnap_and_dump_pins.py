#!/usr/bin/env python3
"""Stage read-only adjudicated PRE-SNAP and generate SHA256SUMS.txt + pin dump for HARDWARE_INTERFACE.json."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
R2_EXEC = REPO_ROOT / "_r2_readonly_extract" / "06_execution_evidence" / "native_r6r2_validation_results" / "executed_inputs" / "01_hardware_kicad" / "kicad_project"
R2_FP = REPO_ROOT / "_r2_readonly_extract" / "01_hardware_kicad" / "footprints"
PRE_SNAP = REPO_ROOT / "engineering" / "master_r5_r6_r3" / "pre_snap"
OUT_PINS = REPO_ROOT / "engineering" / "master_r5_r6_r3" / "a0_truth_table" / "presnap_key_ic_pins.json"


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    if PRE_SNAP.exists():
        shutil.rmtree(PRE_SNAP)
    (PRE_SNAP / "kicad_project").mkdir(parents=True, exist_ok=True)
    shutil.copytree(R2_FP, PRE_SNAP / "footprints")

    stems = [
        "PCB1_Right_Main_r6r2",
        "PCB2_Left_Sub_30mm_r6r2",
        "PCB3_Right_Tail_USBC_r6r2",
    ]
    copied = []
    for st in stems:
        for ext in (".kicad_pcb", ".kicad_sch", ".kicad_pro", ".kicad_dru"):
            src = R2_EXEC / f"{st}{ext}"
            dst = PRE_SNAP / "kicad_project" / f"{st}{ext}"
            shutil.copy2(src, dst)
            copied.append(dst)
    shutil.copy2(R2_EXEC / "fp-lib-table", PRE_SNAP / "kicad_project" / "fp-lib-table")
    copied.append(PRE_SNAP / "kicad_project" / "fp-lib-table")

    # Also copy footprints into SHA256SUMS
    all_files = sorted(p for p in PRE_SNAP.rglob("*") if p.is_file())
    lines = []
    for f in all_files:
        rel = f.relative_to(PRE_SNAP).as_posix()
        lines.append(f"{sha256_file(f)}  {rel}")
    (PRE_SNAP / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Dump key IC / connector pins via WSL2 pcbnew
    wsl_code = f"""
import json, pcbnew
base = "{win_to_wsl(PRE_SNAP / 'kicad_project')}"
boards = [
    ("PCB1", "PCB1_Right_Main_r6r2.kicad_pcb"),
    ("PCB2", "PCB2_Left_Sub_30mm_r6r2.kicad_pcb"),
    ("PCB3", "PCB3_Right_Tail_USBC_r6r2.kicad_pcb"),
]
wanted = {{"U1","U2","U3","U4","U5","U6","U7","U8","U9","U10","U11","U12","U13","U14","U15","U16","U17","U18","U19","U20","U21","U22","U23","U24","U25","U26","U27","U28","U29","U30","U31","U32","U33","U34","U35","J_FPC_R1","J_FPC_L1","J_TAIL_1","J_TAIL_3","J_USB","J_CAM","J_OPT","Y1","MK1","MK2","J_POGO_R","J_POGO_L","J_BAT_RB","J_BAT_LB","J_SPK_R","J_SPK_L"}}
out = {{}}
for bn, fn in boards:
    b = pcbnew.LoadBoard(f"{{base}}/{{fn}}")
    bdata = {{"all_nets": sorted([str(n) for n in b.GetNetsByName() if str(n)]), "footprints": {{}}}}
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        if ref in wanted or ref.startswith("J_") or ref.startswith("U") or ref.startswith("MK") or ref.startswith("Y"):
            pos = fp.GetPosition()
            pads = []
            for p in fp.Pads():
                pads.append({{"num": p.GetNumber(), "net": p.GetNetname()}})
            bdata["footprints"][ref] = {{
                "value": fp.GetValue(),
                "fpid": str(fp.GetFPIDAsString()),
                "layer": b.GetLayerName(fp.GetLayer()),
                "x_mm": round(pcbnew.ToMM(pos.x), 3),
                "y_mm": round(pcbnew.ToMM(pos.y), 3),
                "rot_deg": round(fp.GetOrientationDegrees(), 1),
                "pads": pads,
            }}
    out[bn] = bdata
print(json.dumps(out, indent=2))
"""
    raw = subprocess.check_output(["wsl", "-d", "Ubuntu-24.04", "-e", "python3", "-c", wsl_code])
    OUT_PINS.write_bytes(raw)
    print(f"PRE-SNAP staged ({len(all_files)} files) and pin map written to {OUT_PINS.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
