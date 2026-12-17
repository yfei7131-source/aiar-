# ZYD HALO｜IC01-R1-S-00｜ZYD-HALO-00-MASTER

- **Governance**: `NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized = false`｜`final_architecture_selected = false`｜`SNAP-1 BLOCKED`｜`DEC-77 <= 2000 CNY hard / <= 1500 CNY opt`
- **Branch**: `agent/master-r5-r6-r3` (Parent HEAD: `c7750726836bb87ce927b19d5616cb87df56dfe1`; Central Auth: `b519e93d2c0675047263241965c16aa751276254`)
- **Write Scope**: Exclusively `engineering/master_r5_r6_r3/ic01_r1s_closure/`. Formal 3-board PCBs (`1db37ef3`, `338` FPs) are untouched.

## Summary of S0 / S1 / S2 Closures (HW-01..04)
1. **S0 (`R1R-GPT-HW-01`, `R1R-GPT-HW-02`)**:
   - Reproduced all 6 solver counterexamples (CE01 central `1x1 mm` / `0.05 mm` obs / `0.95x1 mm` item false UNSAT; CE02 clearance separation; CE03 rotation; CE04 sub-grid inflation; CE05 `>250` cands stride-2 false UNSAT; CE06 node-limit truncation).
   - Replaced discrete grid with exact continuous-coordinate HiGHS MILP + exact floating-point CMER + Shapely + native FreeCAD 1.1.3 (OCC 7.9.3) 3D BRep audit, enforcing strict 4-state verdicts (`FEASIBLE_WITNESS_VERIFIED`, `PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL`, `NOT_FOUND_WITHIN_BUDGET`, `UNKNOWN`).
   - Proved PCB1 Opt1 (`3`-WSON / `4`-tall) & Opt2 (`2`-WSON / `3`-tall) `PROVED_INFEASIBLE_UNDER_EXPLICIT_MODEL` on frozen existing 183-FP PCB1 positions (both `edge = 0.30 mm` & `edge = 0.00 mm`), while scientifically correcting R1-R's `0201`-stripped upper bound (`PROVED_INFEASIBLE` at `edge = 0.30 mm`, `FEASIBLE_WITNESS_VERIFIED` only if ALL `0201`s are stripped AND `edge = 0.00 mm`).
2. **S1 (`R1R-GPT-HW-03` & `05_SCM` `906dbbae` Conflict Closure)**:
   - Reconciled every SPICE primitive against frozen formal PCB1/PCB2 (`338` FPs), uncovering `+5` omitted physical passives (`+4 C_COMP 220 pF C0G` already priced in `U5-Q06`, `+1 C_SUP_OR 100 nF` inside existing MOQ -> true complete deltas `+25/+21/+27/+23` vs R1-L `351`), cleanly separating non-physical behavioral primitives (`L_trace`, `C_sp_b/C_sm_b` `TLV9002` `C_in` parasitic, `R_sup_bl`, etc.), and resolving all 5 conflicts with pinned `05_SCM` (`BAS16LP-7`, `0201` thin-film scope, `BAT54CT` `0.90 mm MAX`, `MMBT3904LP` vs `SSM3K15AMFV`, `U40/U41/U_CMP`).
3. **S2 (`R1R-GPT-HW-04`, True 4-Branch `TB6`, & `DEC-77` Matrix)**:
   - Reconciled `215 mW` Route A `RB+LB` headroom (`t=50 ms: +1.0209 mA / +1.34%` vs `t=540 ms: +2.8117 mA / +3.69%`, both `UNSAFE_MARGIN_LT_5PCT`).
   - Executed true simultaneous 4-branch `TB6` native `ngspice-42` audit (separating per-branch `< 10 mA` PASS from simultaneous 4-branch sum).
   - Assembled same-version 4-group joint feasibility matrix under `DEC-77 <= 2000 CNY / 1500 CNY` (all 4 groups `FAIL` against pinned `05_SCM` `906dbbae` lowest conditional public ref `3206.42 CNY`, `RFQ 0/5`, `final_architecture_selected = false`).

## Reproducibility
Run `python run_all_ic01_r1s_verify.py` to verify all 15 pinned blobs, S0/S1/S2 results, FreeCAD 3D audit, and manifest hashes.
