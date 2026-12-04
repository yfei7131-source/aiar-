---
name: halo-eda-executor
description: "ZYD HALO 6-layer HDI KiCad 9.0.9 headless EDA execution skill for Agent 0. Performs transactional placement, fine-pitch escape fanout, 6-layer obstacle-aware routing, native copper pours (ZONE_FILLER), surgical hole_clearance repair, mechanical interface verification, and selective JSON patch export/apply with native DRC/ERC and Agent 1 QA regression gating."
license: MIT
metadata:
  author: ZYD HALO EDA-01 (Agent 6)
  version: "1.0.0"
  primary_engine: "KiCad 9.0.9 Native (WSL/Linux pcbnew + kicad-cli)"
---

# HALO EDA Executor Skill (For Agent 0)

Headless, deterministic, transaction-safe EDA execution layer for **ZYD HALO** 6-layer HDI KiCad projects (`PCB1_Right_Main`, `PCB2_Left_Sub_30mm`, `PCB3_Right_Tail_USBC`).

Designed to replace fragile GUI/connector workflows and naive 2-layer point-to-point scripts with repeatable, native-DRC-verified engineering edits.

## Hard Execution Invariants (NON-NEGOTIABLE)

1. **Engine Lock — KiCad 9.0.9 ONLY for Writes**:
   - All `.kicad_pcb` mutations MUST run via **KiCad 9.0.9** (`wsl python3 ...` + `/usr/bin/kicad-cli 9.0.9`).
   - **NEVER save a baseline `.kicad_pcb` with KiCad 10.0.7**: KiCad 10 upgrades the file header to `(version 20260206)`, causing KiCad 9.0.9 (`kicad-cli pcb drc`) to fail with exit code `3`. KiCad 10 is permitted for read-only inspection / secondary cross-check only.
2. **Zero Rule Relaxation & Zero Valid-Copper Deletion**:
   - `.kicad_dru` and `.kicad_pro` SHA-256 MUST remain byte-identical before and after every edit.
   - NEVER delete existing valid tracks, vias, or footprints to improve DRC/ERC metrics. Surgical via relocation (`--repair-hole-clearance`) must preserve 100% net connectivity and log every relocated via and reconnected segment.
3. **Through-Via Drill Clearance Law (`hole_clearance >= 0.20 mm`)**:
   - On JLCPCB 6L Free-POFV (`0.35 mm` via OD / `0.20 mm` drill / `0.09 mm` copper clearance), **via drill-to-copper clearance** (`0.10 + 0.20 = 0.300 mm` from center to any different-net copper edge on ALL 6 layers) is STRICTER than copper-to-copper (`0.175 + 0.09 = 0.265 mm`), and `hole_to_hole >= 0.25 mm` (`0.450 mm` center-to-center) applies even between same-net vias. Every via placement MUST pass continuous 6-layer verification.
4. **No Unverified Format Conversion**:
   - Do NOT convert KiCad 9 projects into EasyEDA Pro (`.epro2`) for production routing unless a lossless round-trip audit verifies 100% preservation of footprints, pads, nets, 6 copper layers, tracks, vias, copper zones, and `.kicad_dru` custom rules.
5. **Dual-Gate Verification After Every Mutation**:
   - Gate 1: **Agent 1 QA Interface (`zyd_qa diff` / `drc-erc`)** + native **KiCad 9.0.9 `kicad-cli pcb drc --severity-all`**.
   - Gate 2: **Mechanical Interface Guard (`check-mech`)** against Agent 4 `MECHANICAL_INTERFACE` / R5-R6-R1 CAD envelopes (Z-stackup height per X-zone, board outline clearance `>= 0.20 mm`, RF antenna keepout).
   - Any new DRC error, short, rule drift, or mechanical violation triggers **automatic rollback**.

## Standard Agent 0 Workflow

### Step 1: Probe Toolchain & Inspect Target Region
```powershell
# From Windows (wrapper routes seamlessly to WSL KiCad 9.0.9)
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 probe
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 inspect <pcb_path> --region "5.0,0.0,17.5,7.8" --with-drc
```

### Step 2: Check Mechanical Constraints Before Touching Copper/Placement
```powershell
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 check-mech <pcb_path> [--mech-spec <agent4_mech.json>]
```

### Step 3A: Option 1 — Selectively Apply Pre-Verified Patch (`halo_eda_patch_v1`)
Always run `--dry-run` first, optionally filter by `--nets`, then apply with native DRC rollback protection:
```powershell
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 apply-patch `
  --target <active_r6r2.kicad_pcb> `
  --patch .\engineering\eda\patches\region_b_power_patch.json `
  --nets "SW_3V3,3V3,VSYS,VBUS_5V,GND" `
  --dry-run

# Apply to output copy (never overwrite active master directly before review)
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 apply-patch `
  --target <active_r6r2.kicad_pcb> `
  --patch .\engineering\eda\patches\region_b_power_patch.json `
  --out <candidate_r6r2_patched.kicad_pcb>
```

### Step 3B: Option 2 — Execute Fresh Local Routing / Escape / Copper Pour / DRC Repair
```powershell
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 route-region `
  --input <input.kicad_pcb> `
  --output <candidate_out.kicad_pcb> `
  --region "17.5,0.0,31.5,7.8" `
  --add-gnd-zones "In2.Cu" `
  --repair-hole-clearance `
  --export-patch <delta_patch.json> `
  --report <run_report.json>
```

### Step 4: Transactional Placement Adjustment (When Needed)
```powershell
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 place <input.kicad_pcb> `
  --ref <REFDES> --dx 0.15 --dy 0.0 --out <candidate_out.kicad_pcb>
```

### Step 5: Independent Diff & QA Gate (Agent 1 + Native KiCad 9.0.9)
```powershell
.\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 check-drc `
  --before <input.kicad_pcb> `
  --after <candidate_out.kicad_pcb> `
  --region "17.5,0.0,31.5,7.8" `
  --out-dir <qa_out_dir>
```

## References

- [KiCad 9 Safety & Compatibility Rules](references/kicad9-safety-rules.md)
- [High-Density Escape, Power Pour & DRC Repair Playbooks](references/routing-playbooks.md)
- Full API Contract: `engineering/eda/EDA_EXECUTION_API.md`
