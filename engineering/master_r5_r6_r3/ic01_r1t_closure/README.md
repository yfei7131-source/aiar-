# ZYD HALO｜IC01-R1-T-00｜00 MASTER Isolated Engineering Closure

- **Task**: `IC01-R1-T-00` (`DEC-88`, `DEC-89`, `DEC-94`)
- **Window / Branch**: `ZYD-HALO-00-MASTER` / `agent/master-r5-r6-r3`
- **Fixed Parent HEAD**: `9a842f7a8e65cee106afce74e71b27aa9edc2693`
- **Central Contract**: `9e4df9cac8dbc7ca5c6e6c6641818dcfdbd963a4:research/INT-02/CR01-R5-R6-R3/IC01-R1-T/TASK_PLAN_AND_PROMPTS.md` (Blob `35d47514a222576348c02b7921b30262812776b3`)
- **Overall Verdict**: `REWORK_SCOPED_T0_PASS_T1_INTEGRATED_ELIMINATED_AND_P02C2_HOTPLUG_DEFECT_OPEN`
- **Governance**: `NOT FROZEN / NOT FOR FAB` · `SNAP-1 BLOCKED` · `formal_routing_authorized = false` · `formal_pcb_1db37ef3_unmodified = true` · 38 Gates `6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`

## Key Results Summary

1. **T0 Continuous-Space Geometry Fix & PCB1 Re-Audit (`T0_GEOMETRY_REGRESSION.json`, `geometry_proof/T0_FREECAD_1_1_3_CLEARANCE_AUDIT.json`)**:
   - Reproduced `R1S-GPT-HW-01` (Big-M overhang obstacle false infeasibility) & `R1S-GPT-HW-02` (empty-items valid-zone false infeasibility) on pinned `759df70a`.
   - Implemented lossless expanded-zone clipping + `(0,0)`-shifted local frame + exact domain-valid per-constraint Big-M + mandatory independent zero-floating-point `fractions.Fraction` infeasibility certificates (floating-point HiGHS `status=2` without exact cert strictly demoted to `UNKNOWN`).
   - Verified `CE01..CE12` (12/12 PASS) and re-audited 21 fixed PCB1 models + FreeCAD 1.1.3 / OCC 7.9.3 `distToShape()` audit. Newly proved Opt1 2-WSON Z2 witness fails at positive clearance `0.05 mm` (`2.595 - 0.10 = 2.495 < 2.50 mm`).

2. **T1 Integrated Power Necessary Conditions & Asymmetric Finite-Bus `ngspice-42` Audit (`T1_INTEGRATED_POWER_NECESSARY_GATES.json`)**:
   - Audited 8 verbatim primary TI/ADI PDFs (`LM66200 SLVSG04` correcting `05_SCM` `SLVSFZ5` citation, `TPS2116`, `LM66100`, `LM73100`, `TPS25210`, `LTC4415`, `LTC4413`, `MAX40200`) and executed 21 full-convergence native `ngspice-42` simulations (all `rc=0`, 0 aborts).
   - **`2× TI LM66200DRLR` (`SYS-IC-02`) -> `ELIMINATED_STOP_LAYOUT`**: (a) Single-active-channel priority MUX fails 4-cell `400 mW` (`2` active cells, `76.5 mA -> 1.145 V` collapse) and single-temple `190 mW` (`1` active cell, `38.5 mA -> 1.149 V` collapse); (b) senses `V_OUT - V_IN` across `40..48 mΩ R_ON` -> `I_rev,trip = 1.05..1.46 A` DC (`I_RCB = 1.4/4.0 A` in `SLVSG04` p.6!), causing permanent DC reverse latch `< 1.46 A` (`-1.378 A` on `LR`) and `1.06..1.59 A` transient peaks (`510.6 mA` async hot-plug) >> `TB6 < 10 mA`; (c) `t_RCB MAX` & unencrypted SPICE model absent (`BLOCKED`). All 7 commercial peers also fail `TB6` (`281..1,708 mA`).
   - **Discrete `P02-C2` Affected Asymmetric Hot-Plug Regression -> NEW P0 Defect `R1T-HW-P02C2-ACCLAMP-PRETRIP-01`**: While `24/50 mV/µs` asymmetric finite-bus ramps stay `2.65..3.49 mA/branch`, real physical `4.15 V -> 3.20/3.35 V` temple hot-plug on complete `HALO_BRANCH_R1R_E96` drives `RR = -82.55 mA (80 ns) / -83.86 mA (600 ns)` & `RB = -26.85 mA` because `187k/200k` pre-trips `X_cmp` LOW (`1.96 mV`) during normal `+14 mV` forward conduction, depleting AC-coupled `C_bp_f = 150 pF` before the surge arrives; `50 ns` fast bounce drives `LB = -35.68 mA`.

3. **T2 Joint Candidate Matrix & Reconciliation (`T2_CANDIDATE_JOINT_MATRIX.json`)**:
   - Reconciled per-refdes physical vs behavioral ledger (`+25/+21/+27/+23` vs R1-L `351` -> `376/372/378/374`, formal `338` read-only; conditional `+1` `C_U41_VDD`; `24× 0402 RT0402` area open).
   - Verified `05_SCM`'s `60+` footprint reduction claim is arithmetically real (`-112` net FPs vs R1-S Opt1 `376`), yet electrically invalidated for `LM66200DRLR`, invalidating pinned `05_SCM` Tier 2a/2b `<= ¥2,000` scenarios (`-¥600.87` removed; Tier 1 `¥2,175.39 > ¥2,000`, Tier 0 `¥3,285.42`, RFQ `0/5`).
   - Corrected `215 mW` measurement-window wording (`AVG(40..50 ms) = 75.1791 mA (+1.0209 mA)` vs point `50.0 ms = 73.9060 mA (+2.2940 mA)` vs `AVG(530..545 ms) = 73.3883 mA (+2.8117 mA)` vs peak `76.1754 mA`).

## Reproducible Verification

```bash
python engineering/master_r5_r6_r3/ic01_r1t_closure/run_all_ic01_r1t_verify.py
```

## Integrity & Self-Exclusion Rules
- `MANIFEST.json` covers every file in `ic01_r1t_closure/` EXCEPT `MANIFEST.json` and `SHA256SUMS.txt`.
- `SHA256SUMS.txt` covers every file in `ic01_r1t_closure/` (including `MANIFEST.json`) EXCEPT `SHA256SUMS.txt`.
- External ZIP digest `ZYD_HALO_IC01_R1_T_00_MASTER.zip.sha256` is computed externally after ZIP closure and is NEVER embedded inside the ZIP.
