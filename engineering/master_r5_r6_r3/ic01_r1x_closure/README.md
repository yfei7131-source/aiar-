# ZYD HALO | IC01-R1-X-00 (`00 MASTER`) — Isolated Research Increment

- **Task / Authorization**: `INT-02 / IC01-R1-X-00` (`DEC-121`, `DEC-125`)
- **Governance**: `ISOLATED_RESEARCH_ONLY / NOT FROZEN / NOT FOR FAB` (`SNAP-1 BLOCKED`, `M09 FAIL`, `T02 OPEN`, `02 FW WAIT_PIN`, formal 338-FP PCB `1db37ef3` untouched)
- **Contract Anchor**: `b6aaf3e4ef70d7cab3f0fd939d7c1caf4faedb11` (`TASK_PLAN_AND_PROMPTS.md` Blob `7fd8c9404cf74af4cd30b9bbf439a1372b3b7fdf`)
- **Engineering Parent**: `f622db77cc5403b9196087eaa0163da0236c3ec5` (`agent/master-r5-r6-r3`)
- **Overall Verdict**: `REWORK_SCOPED_EVIDENCE_DELIVERED`

## Summary of Native Findings (63/63 `ngspice-42` runs, `rc=0`)

1. **X0 (`X0_TRANSIENT_AND_CELL_SOA_BOUNDARY.json`, 14 runs)**:
   - Reconciled R1-W `w1_c05` (`136.7753 mA`) / `w1_c07` (`136.4911 mA`): proven to be the **4-branch pre-disconnect sum** at `t=30.000 ms` (`~34 mA/cell × 4`), **NOT** a single cell. True post-disconnect `RB` single-cell peak is `33.37 mA` (ideal HW ctrl), `42.59 mA` (`WC_LOW S1`), and `45.36 mA (K2-OD) / 45.35 mA (K2-PP)` (`WC_HIGH S1`, `3.08 ms > 38.1 mA`).
   - Two-factor causal proof of why `S1 (2 ms)` passed in R1-V `C2` (`3.0504 V`) but failed in `K2-OD` (`2.9603 V`): `-81.7 mV` from fast-CL (`4.7k/470p`) eliminating legacy `221 µs` `>50 mA` overcurrent borrowing + `-7.3 mV` from `R_SM_B = 174k` vs `178k`.
   - `R_shunt` and `DMG2301L`/`NTS4101P` pass model/datasheet SOA; **PACK-142/149 cell pulse-SOA** remains strictly **`BLOCKED`** (`RFQ 0/5`).

2. **X1 (`X1_HW_SHED_AND_WAVEFORM_EVIDENCE.json`, 49 runs)**:
   - **Real PCB Power-Tree Audit (`contracts/HARDWARE_INTERFACE.json`)**: `ESP32-S3 (U1)` on-chip Wi-Fi/BLE PA shares undivided `3V3` and **CANNOT be independently hardware-cut**. Real non-MCU external `3V3` peripherals (`MK1+MK2+BMI270`) total max `~13 mW` -> **INSUFFICIENT FAIL (`2.8753 V OD / 2.8755 V PP`)**. Real `U5 LP5907 1V8 EN` gating (`35 mW 1V8 / ~64 mW Route B 3V3`) reaches only `2.9940 V OD / 2.9942 V PP` at `2 ms` step (`2.8819 V` at `4 ms`) -> **FAIL `< 3.00 V` & `BLOCKED` by `1V8/3V3` I/O back-powering**. R1-W `S_HW_COORD (115 mW)` is strictly reclassified as **`IDEAL_SWITCH_MODEL_CONTROL_ONLY`**.
   - **02-FW Step-and-Hold (`1.60×` charge deficit)**: At `250 mW` pre-fault `3V3`, `2.0 ms` Step-and-Hold **FAILS** on BOTH `K2-OD` (`2.8401 V B170 / 2.9016 V A190`) and `K2-PP` (`2.8403 V B170 / 2.9018 V A190`). Real-PCB-honest research candidate (`+0 FPs`, Plane A `114 mW` only, ZERO unproven `2 ms` FW): capping low-SOC 4-cell pre-fault `3V3 <= 155 mW` clears **`3.0718 V (OD) / 3.0720 V (PP) >= 3.05 V`** at `4.0 ms` Step-and-Hold (unfrozen research proposal).
   - **Targeted K2 Electrical Stress (`23/23` MODEL PASS on BOTH `K2-OD` & `K2-PP`)**: Fast-CL loop `0.000 mA` steady ripple across `0/60 °C`, `10–264 µF`; shared `vout` divider cuts `50 mV/µs` surge reverse peak `3.05×` (`0.86 mA` vs `2.63 mA` unshared); `20× 0402 (0.1%) + 8× 0201 (1%) R_sm` corners zero-chatter & `0.0000 mA` reverse; MLCC DC-bias down to `1.8 µF` + `10 nH` + `600 ns` bounce passes **`TB6 <= 2.86 mA << 10.0 mA`** (with `661–713 mA` microsecond forward `LR` bounce spike flagged for `BLOCKED` cell pulse-SOA).

3. **X2 (`X2_K2_INTERFACE_AND_DELTA_LEDGER.json`)**:
   - Research-exchange ledger freeze (NOT product freeze): strict 4-category accounting separation (`K2-OD-BASE: 363 FPs / 353 physical / 10 non-component / 05-owned procurement`; `K2-PP-BASE: 359 FPs / 349 physical / 10 non-component`; `20` power-delta precision `0402` -> `22` whole-board). Formal 338-FP PCB `1db37ef3` verified untouched by SHA-256.

## Standalone Verification

```bash
python run_all_ic01_r1x_verify.py
```
