---
name: halo-eda-executor
description: "ZYD HALO 6-layer HDI KiCad 9.0.9 headless EDA execution skill (v3.0.0-eda03). Provides manifest-locked 7-gate atomic patch export/apply (halo_patch_engine_v3.py), SI/PI-disciplined reference/power plane & priority net-transactional 6L routing (halo_v3_sipi_router.py), return-path/IR-drop/blocker auditing (sipi_return_current_audit.py), and transactional placement/mechanical guards for Agent 0 and Agent 1."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.0.0"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli)"
---

# HALO EDA Executor Skill (`v3.0.0-eda03`)

Deterministic, manifest-locked, SI/PI-disciplined 6-layer KiCad 9.0.9 execution layer for ZYD HALO (`PCB1_Right_Main`, `PCB2_Left_Sub_30mm`, `PCB3_Right_Tail_USBC`).

## Non-Negotiable R3 Execution Invariants

1. **KiCad 9.0.9 Write Lock & Controlled Zone Refill**:
   - All writes run in WSL2 KiCad `9.0.9` (`pcbnew` + `kicad-cli`). Windows KiCad `10.0.7` is strictly isolated-copy read-only (never saved back).
   - KiCad 9 zone refill runs via `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` on an isolated staged copy (`kicad_project/` + `../footprints/` + `../symbols/`), logging **both pre-refill and post-refill SHA-256** before running `kicad-cli pcb drc --schematic-parity --severity-all --all-track-errors`.
2. **Unconditional Target SHA & Manifest Lock (Zero SHA Bypass)**:
   - `halo_patch_engine_v3.py` verifies `.kicad_pcb`, `.kicad_sch`, `.kicad_pro`, `.kicad_dru`, `fp-lib-table`, `sym-lib-table`, library digests, `pad_net_map_sha256`, and `process_stackup_manifest`. Missing `.kicad_sch` returns `BLOCKED` (`rc=3`) rather than falling back to plain DRC.
3. **7-Gate Atomic Commit / Rollback**:
   - Rolls back automatically (`rc=1`, target/output untouched) on any new short, new DRC error, new DRC warning (total or per-type), unconnected regression, unauthorized legacy copper mutation, rule/footprint drift, or new schematic-parity conflict.
4. **SI/PI & Process Discipline (`DRC 0 != SI/PI PASS`)**:
   - Default strictly to `0.35/0.20 mm` through-vias (`hole_clearance >= 0.20 mm`, `hole_to_hole >= 0.25 mm`); never self-enable blind/buried/POFV vias without `05_SCM` evidence + `00_MASTER` approval.
   - No blind 6-layer full pours and **no daisy-chaining `GND`/`VSYS`/`VBUS_5V` via long thin signal traces**.

## Key Entrypoints

```bash
# 1. Phase A 01_QA Independent Admission Suite (9 positive + adversarial tests)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. Manifest-Locked Atomic Patch Dry-Run & Apply (--pcb and --target both supported)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --pcb <TARGET.kicad_pcb> --patch <PATCH_V3.json> --dry-run

python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> --patch <PATCH_V3.json> \
  --out <OUT.kicad_pcb> --report <LEDGER.json>

# 3. SI/PI-Disciplined Priority Net-Transactional 6L Router (Phase C SNAP-1 or Isolated Experiments)
python3 engineering/eda/EDA-03/tools/halo_v3_sipi_router.py \
  --board-key <PCB1|PCB2> --pcb <INPUT.kicad_pcb> \
  --out <OUT.kicad_pcb> --workdir <ISOLATED_DIR> \
  [--whitelist <00_APPROVED_WHITELIST.json>]
```

See full specification in `engineering/eda/EDA_EXECUTION_API.md`.
