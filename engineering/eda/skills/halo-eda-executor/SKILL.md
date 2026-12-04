---
name: halo-eda-executor
description: "ZYD HALO 6-layer JLC06081H KiCad 9.0.9 headless EDA execution skill (v3.1.0-ic01). Provides 01_QA-aligned 10-field canonical hash & 8-gate normalized atomic patch export/apply/verify (halo_patch_engine_v3.py), dynamic 04_ME v2.0 + 05_SCM JLC06081H SI/PI-disciplined 6L routing (halo_v3_sipi_router.py), return-path/IR-drop/via-DFM/blocker auditing (sipi_return_current_audit.py), and transactional placement guards for Agent 0 and Agent 1."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.1.0-ic01"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli)"
---

# HALO EDA Executor Skill (`v3.1.0-ic01`)

Deterministic, manifest-locked, SI/PI-disciplined 6-layer KiCad 9.0.9 execution layer for ZYD HALO (`PCB1_Right_Main`, `PCB2_Left_Sub_30mm`, `PCB3_Right_Tail_USBC`).

## Non-Negotiable R3 / IC01 Execution Invariants

1. **KiCad 9.0.9 Write Lock & Controlled Zone Refill**:
   - All writes run in WSL2 KiCad `9.0.9` (`pcbnew` + `kicad-cli`). Windows KiCad `10.0.7` is strictly isolated-copy read-only (never saved back).
   - KiCad 9 zone refill runs via `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` on an isolated staged copy (`kicad_project/` + `../footprints/` + `../symbols/`), logging **both pre-refill and post-refill SHA-256** before running `kicad-cli pcb drc --schematic-parity --severity-all --severity-exclusions --all-track-errors`.
   - Safe legacy copper removal uses `board.Delete(item)` (never `Remove()`).
2. **Unconditional 10-Field Canonical Manifest Lock (Bit-for-Bit Aligned with `01_QA`)**:
   - `halo_patch_engine_v3.py` enforces `.kicad_pcb`, `.kicad_sch`, `netlist_sha256` (bit-for-bit compatible with `01_QA`), `.kicad_dru`, `.kicad_pro`, `fp-lib-table`, `sym-lib-table`, `footprints/` & `symbols/` tree digests, `process_manifest_sha256`, and `pad_net_map_sha256`. Missing `.kicad_sch` returns explicit `BLOCKED` (`rc=3`).
3. **8-Gate Normalized Atomic Commit / Rollback (`qa_admission_self_signed = false`)**:
   - Rolls back automatically (`rc=1`, target/output untouched) on any short, new normalized DRC rule error ID, new normalized warning ID (blocks swaps), added exclusion, unconnected regression, unauthorized legacy track/via/copper-zone/whitelist mutation, footprint `(x,y,rot,layer,value,fpid)` or keepout/rule drift, schematic-parity/netlist drift, forbidden `008004` passive, or strict SI/PI / process via-in-pad violation.
4. **SI/PI & `05_SCM` `JLC06081H` Process Discipline (`DRC 0 != SI/PI PASS`)**:
   - Default strictly to `R3_DEFAULT_6L_TH_STD` (`0.40/0.20 mm` through-vias, `0.10 mm` annular ring, `via_in_pad_allowed=false`); never self-enable POFV or blind/buried vias without `05_SCM` + `00_MASTER` approval.
   - `JLC06081H` stackup (`F.Cu Sig1 / In1.Cu GND2 / In2.Cu Sig3 / In3.Cu PWR4 VSYS / In4.Cu GND5 / B.Cu Sig6`): zero blind outer pours and **zero daisy-chaining `GND`/`VSYS`/`VBUS_5V`/`V5_POGO_L` via long thin `<0.16 mm` signal traces**.
   - Dynamically consumes `04_ME` `MECHANICAL_INTERFACE.json` v2.0 (`--mech-spec`) and `05_SCM` `pcb_process_matrix_r3.json` (`--process-manifest`).

## Key Entrypoints

```bash
# 1. IC01 01_QA Pre-Admission Suite (13 native KiCad 9.0.9 positive + adversarial tests)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. Manifest-Locked Atomic Patch Dry-Run, Apply & Read-Only Verify
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --pcb <TARGET.kicad_pcb> --patch <PATCH_V3.json> --dry-run

python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> --patch <PATCH_V3.json> \
  --out <OUT.kicad_pcb> --report <LEDGER.json> \
  --process-manifest <sourcing/data/pcb_process_matrix_r3.json> --strict-sipi --enforce-process-rules

python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py verify \
  --base <BASE.kicad_pcb> --candidate <CANDIDATE.kicad_pcb>

# 3. SI/PI-Disciplined Priority Net-Transactional 6L Router (IC01-3 SNAP-1 Execution)
python3 engineering/eda/EDA-03/tools/halo_v3_sipi_router.py \
  --board-key <PCB1|PCB2|PCB3> --pcb <SNAP1.kicad_pcb> \
  --out <OUT.kicad_pcb> --workdir <ISOLATED_DIR> \
  --mech-spec <mechanical/MECHANICAL_INTERFACE.json> \
  --process-manifest <sourcing/data/pcb_process_matrix_r3.json> \
  --in2-mode signal [--whitelist <00_SIGNED_WHITELIST.json>]
```

See full specification in `engineering/eda/EDA_EXECUTION_API.md`.
