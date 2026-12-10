# ZYD HALO | IC01-R1-V-04 (04 ME | DEC-107)

**Governance Status**: `NOT FROZEN / NOT FOR FAB / ISOLATED_STUDY_ONLY / C2_C3_ELECTRICAL_UNPASSED`  
**Window**: `ZYD-HALO-04-ME` | **Branch**: `agent/me-02` | **Parent Commit**: `b54a45ed21193ff29a3e6ce09d01eac3d0c71288`  
**Verdict**: **`REWORK`** (`REWORK_TIER0_FALSIFIED_PCB1_FIXED_MODEL_AND_0P40MM_TH_DFM_FAIL_PCB2_CONDITIONAL_SPACE_PASS`)

## Reproducible Native Execution Pipeline

All scripts operate strictly READ-ONLY on frozen git commits (`1db37ef340f7be0386f54af3e274f8d554732c5b` formal 3-board PCBs, `c556216f2f7717f63d7bc86a091b681c5fa02a6a` 00 R1-U candidates, `b54a45ed21193ff29a3e6ce09d01eac3d0c71288` 04 R1-Q baseline & historical 330-FP reference shell, `893949ccc2e9cf6a15259cbad3992c5b35725731` 05 R1-U primary TI PDFs) and write ONLY inside `engineering/me/ic01_r1v/`:

1. **Read-only KiCad 9.0.9 formal PCB extraction (WSL2)**:
   ```bash
   /usr/bin/python3 engineering/me/ic01_r1v/scripts/extract_kicad9_formal_ro.py
   ```
2. **Preflight, V0 Entity/Package Ledger, V1 Continuous MILP/MaxRects & 0.40mm Ordinary-TH DFM, V2 Mass/Thermal Matrix (Python 3.14 + SciPy HiGHS + Shapely)**:
   ```powershell
   python engineering/me/ic01_r1v/scripts/run_r1v_v0_v1_v2_solver.py
   ```
3. **Native FreeCAD 1.1.3 (OCC 7.9.3) 3D B-Rep Audit, Tier-0 Falsification & Isolated FCStd/STEP Export + Reload Verification (WSL2)**:
   ```bash
   /mnt/d/ZYD-Toolchain/freecad/bin/freecadcmd engineering/me/ic01_r1v/scripts/run_r1v_freecad_3d_audit.py
   ```
4. **Final Deliverable Assembly, Verification Figure, Gate/Defect Matrix, Signoff, MANIFEST & SHA256SUMS**:
   ```powershell
   python engineering/me/ic01_r1v/scripts/finalize_r1v_deliverables.py
   ```

## Strict Integrity Boundaries
- Formal 338-FP PCBs (`1db37ef340f7be0386f54af3e274f8d554732c5b`) are 100% unmodified.
- Historical 330-FP `ZYD_HALO_ME02_Master_Assembly.FCStd` is used strictly as a read-only mechanical shell/FPC/SPK/APG reference and NEVER claimed as same-version.
- No formal routing, board expansion, APG cutout, temple thickening, POFV/HDI approval, or structural freeze was performed.
- `C2` and `C3` electrical gates remain UNPASSED / OPEN; CAD mass & SPICE power-loss models do NOT substitute for physical weighing (`G13/G16`) or `<=41 °C` wear testing (`G26`), which remain `NOT_RUN`.
