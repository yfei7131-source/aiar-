# ZYD HALO | IC01-R1-W-04 (04 ME) — PCB1 Relayout, 0.40mm Ordinary-TH DFM & Same-Version Mass/Thermal Verification

> **Governance**: `NOT FROZEN / NOT FOR FAB` | Isolated ME Research Study Only | Authorized under `DEC-115` & `DEC-117` | Branch `agent/me-02` | Sole Authorized Write Dir `engineering/me/ic01_r1w/`

## 1. Fixed Inputs & Baseline Lock
- **Central R1-W Contract**: `0e3c6e628da93e82109eae2054c9afbe6f922dbd` (`TASK_PLAN_AND_PROMPTS.md` Blob `bd8c428eaa2cb41e028ec50f9ee93523f45fb342`)
- **04 ME Parent Commit**: `1fc2395cf45b4bda651a7b4840f1733ac61c0e5d` (`agent/me-02`)
- **00 MASTER R1-V (Read-Only)**: `e118f40b874073976aa384b2448e64057e8580e0`
- **02 FW R1-Q (Read-Only)**: `de0dd2d0fa33ff22b1c80297f814ed23319b2f00`
- **05 SCM R1-V (Read-Only, incl. Primary TI PDFs)**: `b84c55154d53ca21715f01152427df2c389ca3c2`
- **Formal 3-Board PCB (Read-Only)**: `1db37ef340f7be0386f54af3e274f8d554732c5b` (`183/139/16 = 338 FPs`)
- Full 31/31 pinned Blob/SHA256 verification ledger: `FIXED_INPUT_INDEX.json`.

## 2. Reproducible Native Execution Pipeline
1. **KiCad 9.0.9 Read-Only Formal Extraction (WSL2)**:
   `wsl -e python3 engineering/me/ic01_r1w/scripts/extract_kicad9_formal_ro.py`
2. **W0 + W1 (2D Relayout & DFM `STRAT_A/B/C/D`) + W2 + Verbatim TI `SNOSDA3H` PDF Decode**:
   `python -B engineering/me/ic01_r1w/scripts/run_r1w_w0_w1_w2_solver.py`
3. **FreeCAD 1.1.3 / OpenCASCADE 7.9.3 Native 3D B-Rep Audit & STEP Export/Reload (WSL2)**:
   `wsl -e /mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd engineering/me/ic01_r1w/scripts/run_r1w_freecad_3d_audit.py`
4. **Finalization, 4-Panel CAD View Rendering & Manifest/SHA256 Generation**:
   `python -B engineering/me/ic01_r1w/scripts/finalize_r1w_deliverables.py`

## 3. Core Verdict
- **Overall R1-W ME Verdict**: **`REWORK`** (`REWORK_SPACE_100PCT_CLOSED_377_373_BUT_PCB1_0P40MM_ORDINARY_TH_DFM_FAIL_AND_ELECTRICAL_OPEN`).
- See `DELIVERY_SUMMARY.md`, `SIGNOFF.json`, and `GATE_AND_DEFECT_MATRIX.json` for full item-by-item evidence.
