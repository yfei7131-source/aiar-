# ZYD HALO｜IC01-R1-R-00｜ZYD-HALO-00-MASTER

- **Governance**: `NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized = false`｜`final_architecture_selected = false`｜`SNAP-1 BLOCKED`
- **Branch**: `agent/master-r5-r6-r3` (Parent HEAD: `13c8d364d962dbe37cff7a5887899bc1a93ff032`; Central Auth: `c0c1923bcfc02fe28463305780243b0fe7e6810a`)
- **Write Scope**: Isolated exclusively to `engineering/master_r5_r6_r3/ic01_r1r_closure/`. Formal 3-board PCBs (`1db37ef3`, `338` FPs) are 100% untouched.

## Summary of R0 / R1 / R2 Outcomes
1. **R0 (`R0_DETL_DUAL_DERATING_U40_CLOSURE.json`)**:
   - Reproduced R1-P `DET_L` wiring bug (`RB+LB = 76.2 mA @ 215 mW`: Route A `3.018240 V` unsafe `<5%` margin / Route B `1.055149 V` collapse).
   - Verified corrected true `DET_L` (`RB+RR = 96.6 mA, V_dl=0, V_dr=5`) & symmetric `DET_R` (`LB+LR = 96.6 mA`) at `215/220 mW` (`Route A +23.8%`, `Route B +17.0%` current headroom; Route B `V3min = 3.065757 V` exact 6-digit match to QA `1dd66e51`).
   - Derived dual-small-cell (`RB+LB = 76.2 mA`) safe derated power envelopes (`>=10%` current-limit headroom): **Route A `190 mW` (`+14.1%`)**, **Route B `170 mW` (`+14.1%`)** (UNAPPROVED D08-B proposals), and proved non-DET dual-small-cell faults trigger `U19 Ch1` UVLO requiring FW `GPIO35` mute latch to prevent hiccup cycling.
   - Audited `U40 === TI TPS3808G12DRVR` (`SBVS050 Rev. N pp.7-9`, `CT=Open 12/20/28 ms`, `V_POR <= 0.80 V @ t_rise >= 15 us/V`) and corrected QA's `TPS3840PL30DBVR` mis-citation (`R1Q-GPT-HW-01`).
2. **R1 (`R1_UNIFIED_LEDGER_MPN_AND_PCB1_GEOMETRY.json`)**:
   - Reconciled `R1Q-ME-CNT-01` (`+16/+12/+18/+14` headline vs `+20/+16/+22/+18` ledger) line-by-line while preserving formal `338`-FP anchor.
   - Front-loaded real in-stock MPN closures: `MMBT3904LP-7 -> Toshiba SSM3K15AMFV,L3F` (`SOT-723 0.55 mm MAX`, `-1` FP `R_U41_B`), `189k/49.3k/50.5k E192 -> 187k/49.9k/51.1k E96 RT0402 0.1%`, `15M -> 10M` existing BOM, `178k/200k -> real thin-film RT0402 0.1%` (NO thick-film `RE0201` auto-sub!), `BAS16LP-7` audited + drop-in `ROHM 1SS400CMT2R` (`SOD-923 0.40 mm MAX`), and `D_VDD_OR -> 2x existing RB521CM-30T2R` (`0.40 mm MAX` freeing `3.92 mm²` in `Z2`).
   - **Proved exact global geometric lower-bound infeasibility on frozen 183-FP PCB1** (`0.10 mm` MER + exhaustive branch-and-bound): `F.Cu Front` has `0` WSON slots; `Opt2 Z2` has `0` tall slots; `Opt1 Z2` has exactly `2` pockets (`U15/U18`), packing at most `2/4` (`RA`) or `2/3` (`RB`), and even stripping ALL existing `0201`s leaves a single `2.9x7.2 mm` strip fitting at most `2` WSONs (`floor(7.2/2.5)=2`).
3. **R2 (`R2_AFFECTED_REGRESSIONS_AND_JOINT_FEASIBILITY_MATRIX.json`)**:
   - Verified affected `P02-C2`, `P03`, and `520 ms` integrated energy-ledger regressions in native `ngspice-42` (`rc=0`, residual `< 0.1 uJ`).
   - Assembled same-version 4-group Joint Feasibility Matrix with strict 3-layer separation (`MODEL / MANUFACTURER / PHYSICAL-COMMERCIAL`), honestly preserving PCB1 geometry FAIL, Low-OD `BLOCKED`, QTY=1 `<= ¥3,000` FAIL (`¥3,285.42..¥3,368.60`, `RFQ 0/5`), and `M09 FAIL / T02 OPEN`.

## Reproducibility
Run `python run_all_ic01_r1r_verify.py` to verify all JSON ledgers, exact PCB1 geometry proofs, and manifest integrity.
