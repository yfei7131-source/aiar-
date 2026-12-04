#!/usr/bin/env python3
"""
Read-only cross-verification of KiCad 9.0.9 candidate boards using Windows KiCad 10.0.7
`kicad-cli.exe pcb drc --refill-zones --severity-all --all-track-errors --format json`
(NEVER passes --save-board, preserving 100% KiCad 9.0.9 file version compatibility).
"""
import json, pathlib, subprocess, sys

KICAD10_CLI = r"D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin\kicad-cli.exe"
BASE = pathlib.Path(r"D:\AI-AR眼镜\产品设计\AI眼镜\_halo_eda01_repo\engineering\eda\EDA-02")
EVID = BASE / "evidence"

TARGETS = {
    "baseline_PCB1": BASE / "baseline_locked/PCB1_Right_Main_r6r2.kicad_pcb",
    "baseline_PCB2": BASE / "baseline_locked/PCB2_Left_Sub_30mm_r6r2.kicad_pcb",
    "HALO_EDA01_PCB1": BASE / "workspaces/halo_eda01_asis/PCB1/PCB1_Right_Main_r6r2_halo_out.kicad_pcb",
    "HALO_EDA01_PCB2": BASE / "workspaces/halo_eda01_asis/PCB2/PCB2_Left_Sub_30mm_r6r2_halo_out.kicad_pcb",
    "Novin3dp_k9shim_PCB1": BASE / "workspaces/novin3dp_v2_k9shim/PCB1/PCB1_Right_Main_r6r2_novin_out.kicad_pcb",
    "Novin3dp_k9shim_PCB2": BASE / "workspaces/novin3dp_v2_k9shim/PCB2/PCB2_Left_Sub_30mm_r6r2_novin_out.kicad_pcb",
    "FastRoute_bare_PCB1": BASE / "workspaces/bare_fastroute_v0116/PCB1/PCB1_Right_Main_r6r2_routed.kicad_pcb",
    "FastRoute_bare_PCB2": BASE / "workspaces/bare_fastroute_v0116/PCB2/PCB2_Left_Sub_30mm_r6r2_routed.kicad_pcb",
    "HALO_v2_Hybrid_PCB1": BASE / "workspaces/halo_v2_hybrid/PCB1/PCB1_Right_Main_r6r2_halo_v2_out.kicad_pcb",
    "HALO_v2_Hybrid_PCB2": BASE / "workspaces/halo_v2_hybrid/PCB2/PCB2_Left_Sub_30mm_r6r2_halo_v2_out.kicad_pcb",
}

def main():
    out = {}
    out_dir = EVID / "kicad10_refill_crosscheck"
    out_dir.mkdir(parents=True, exist_ok=True)
    for key, pcb in TARGETS.items():
        if not pcb.exists():
            out[key] = {"status": "MISSING"}
            continue
        dj_p = out_dir / f"{key}_k10_drc.json"
        r = subprocess.run(
            [KICAD10_CLI, "pcb", "drc", "--refill-zones", "--severity-all", "--all-track-errors", "--format", "json", "--output", str(dj_p), str(pcb)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120
        )
        if dj_p.exists():
            d = json.loads(dj_p.read_text(encoding="utf-8"))
            errs = [v for v in d.get("violations", []) if v.get("severity") == "error"]
            warns = [v for v in d.get("violations", []) if v.get("severity") == "warning"]
            shorts = [v for v in errs if "short" in v.get("type", "").lower()]
            from collections import Counter
            out[key] = {
                "rc": r.returncode,
                "errors": len(errs),
                "shorts": len(shorts),
                "warnings": len(warns),
                "unconnected": len(d.get("unconnected_items", [])),
                "error_types": dict(Counter(v.get("type") for v in errs)),
            }
            print(f"  [KiCad 10.0.7 --refill-zones] {key:24s}: errs={len(errs):3d} shorts={len(shorts)} warns={len(warns):3d} unconn={len(d.get('unconnected_items',[])):3d}")
        else:
            out[key] = {"rc": r.returncode, "error": r.stderr[:300]}
    (EVID / "t03_kicad10_refill_crosscheck.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved:", EVID / "t03_kicad10_refill_crosscheck.json")

if __name__ == "__main__":
    main()
