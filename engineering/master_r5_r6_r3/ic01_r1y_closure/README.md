# ZYD HALO | IC01-R1-Y-00 (`00 MASTER`) — Unified Refdes Ledger & Pre-Fault Power Boundary

- **Task / Authorization**: `INT-02 / IC01-R1-Y-00` (`DEC-129`)
- **Governance**: `ISOLATED_EXCHANGE_CANDIDATE_ONLY / NOT FROZEN / NOT FOR FAB` (`SNAP-1 BLOCKED`, `M09 FAIL`, `T02 OPEN`, formal 338-FP PCB `1db37ef3` untouched)
- **Contract Anchor**: `95d4b341e091c31ddc45ce35d80e5cfa8e9bc463` (`TASK_PLAN_AND_PROMPTS.md` Blob `f5a4eb77fc899537b2153dd34e0c4307598287c7`)
- **Engineering Parent**: `f0ac7309ec43d36bec79cb2855eaa23c5c39159f` (`agent/master-r5-r6-r3`)
- **Overall Verdict**: `REWORK_UNIFIED_EXCHANGE_CANDIDATE_DELIVERED`

## Key Native Results (31/31 `ngspice-42` runs, `rc=0`)

1. **`Y0` Unified Authoritative Refdes Ledger (`Y0_UNIFIED_REFDES_LEDGER.json` & `.csv`, 11 `ngspice-42` runs)**:
   - Reconciled `363/359` vs `367/363` vs `371/367`:
     - `363/359` arose from a phantom `-4 C_SP_B` deduction (`C_SP_B` was never instantiated in `04 ME C2-377`).
     - `371/367` arose from 4 discrete `4.7 pF C_SM_B` placeholders in SPICE; `Y0` native `ngspice-42` proves discrete `C_SM_B` is **NOT electrically required** (reclassified as `2.0 pF` native PCB+pin parasitic), whereas removing `C_COMP` (`220 pF`) triggers **`693.1508 mV`** gate oscillation (strictly mandatory).
   - **Authoritative Exchange Counts**:
     - **`K2-OD-UNIFIED-367` (Priority)**: `367` PCB FPs (`208/143/16`), `357` physical mounted SMT, `10` non-component placeholders, `20` delta / `22` whole-board precision `0402`s (+ `2` `10 µF 0402` `C_LOC_R/L`), includes mandatory `C_U41_VDD`.
     - **`K2-PP-UNIFIED-363` (Secondary)**: `363` PCB FPs (`206/141/16`), `353` physical mounted SMT (`-4 R_PU`, retains TI `SNOSDA3H §6.4.3` caveat).

2. **`Y1` Pre-Fault Power Boundary & Extreme `C_LOC` DC-Bias (`Y1_PREFAULT_POWER_BOUNDARY.json`, 20 `ngspice-42` runs)**:
   - Retracted `95–115 mW` independent `3V3` HW switch permanently. `155 mW` is **ONLY the `3V3` rail load** (`P_batt_pre = 334.598 mW` Route B / `311.855 mW` Route A).
   - **Zero-FW-Dependence (`50 ms` no-FW dwell)**: Route B `155 mW` **FAILS (`2.529474 V`)** -> still requires `<=4 ms` FW shed; Route B `135 mW` (`3.083428 V OD / 3.083451 V PP`) and Route A `155 mW` (`3.087864 V`) pass `>= 3.05 V` with ZERO FW response.
   - **Instantaneous Burst Counterexamples**: On an avg-`155 mW` profile, a `330 mW` Wi-Fi/Flash burst collapses `3V3` to **`2.621163 V` (2 ms)** / **`1.333083 V` (4 ms)**; even `250 mW / 1 ms` drops to `2.975801 V`.
   - **SOC & Cold-ESR**: `3.15 V` -> `3.015006 V`; `3.10 V` -> `2.955468 V` FAIL; `0 °C 2× ESR` -> `3.049301 V`.
   - **Extreme `C_LOC` DC-Bias (`1.5 / 1.0 µF @ 4.35 V 60 °C 10 nH 600 ns`)**: All 4/4 runs pass strict `TB6 < 10.0 mA` (worst `3.8729 mA OD / 2.8597 mA PP`), while forward `LR` microsecond bounce spike reaches **`1747.132 mA`** (`PACK-142/149` cell pulse-SOA & `SCM-R1X-BLK-04` remain `BLOCKED`).

## Standalone Verification

```bash
python run_all_ic01_r1y_verify.py
```
