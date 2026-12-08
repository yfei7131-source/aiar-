# ZYD HALO｜IC01-R1-O-00｜ZYD-HALO-00-MASTER Isolated Dual-Route Power Closure

> **Governance Lock**: `NOT FROZEN / NOT FOR FAB` · `formal_routing_authorized = false` · `final_architecture_selected = false` · `verdict = CONDITIONAL` · `38 formal gates = 6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED` · `AR 40% / A0 75% / 2/11 = 18.2% / 82/100`.
> **Write Boundary**: Strictly isolated under `engineering/master_r5_r6_r3/ic01_r1o_closure/`; all formal PCBs/copper (`bbb4ee3d`), formal BOM, DRU, `contracts/HARDWARE_INTERFACE.json`, historical `H00-B..R1-N` directories, other windows, and `main` remain 100% untouched.

## Executive Summary of Native `ngspice-42` Verification (`O01..O04`)

1. **O01 — Unified Single-Version `O01-C1 (80 ns)` Anti-Reverse & Low-OD Audit (`O01_LOW_OD_TPD_IDEAL_DIODE_CLOSURE.json`)**
   - Reproduces R1-N `N02-C1` `80 ns, 50 mV/us` counterexample: **`-14.9676 mA`**.
   - Single frozen parameter set (`R_SM_B=178k, R_FM_B=184k, CINP_F_PF=680pF, C_bn_f=68pF, R_cp_f=220, R_pcol_f=10`, **zero `40 ns -> 80 ns` splicing**, zero added components/Iq) wired verbatim into `O03`:
     - Forward DC (`40/100/250 mA`, `10 uF + 47 uF`, Fwd WC): **`0.0 kHz` chatter (`vgate_pp = 0.0000 V`)**; dynamic load step (`40->250->40 mA`): **`vgate_settled_pp = 0.0012 V`**.
     - `80 ns, 50 mV/us` across `0 / 27 / 60 C` (4 branches): worst-case `LB/LR = -7.3875 / -6.8938 / -6.9765 mA` (`< 10 mA` everywhere!).
     - `24 mV/us` `t_PD` sweep: `80 ns = -1.6219 mA`, `150 ns = -4.7443 mA` (`< 10 mA` even at `150 ns`!).
     - Honest `4-branch` full-circuit bias audit: `1.7347 mA @ 3.15 V` (`0.64 mA` IC-only + dividers/pull-ups, zero added `I_Q` vs `N02-C1`).
   - **Honest Blocker Preserved**: `R1L-HW-K03D-TPD-01` remains **`BLOCKED`** for manufacturer-guaranteed `10/20 mV` low-overdrive max `t_PD` (`Microchip DS22143 Sec 1.0` guarantees `80 ns max` at `100 mV OD, +25 C` only).

2. **O02 — `U40` Manufacturer-Guaranteed POR & `V_POR` Closure (`O02_U40_POR_VPOR_CLOSURE.json`)**
   - Replaces typ-only `U40 TPS3897ADRYR` + `R_u40_1` + `R_u40_2` + `C_CT` with **`U40 TI TPS3808G12DRVR`** (`SBVS050 Rev. N pp. 7-9`: fixed `V_IT = 1.12 V` direct on `VREF_1V25`, `CT = Open` guaranteed `12.0 ms min / 20.0 ms typ / 28.0 ms max`, `V_POR = 0.80 V max`, eliminating `-3` FPs on PCB1).
   - Native `ngspice-42`: `u40_min/typ/max = 12.409 / 20.682 / 28.955 ms`; healthy `3.80 V` = `3.0919 V`; async `V_POR` peak = `0.7151 V` (`0.0324 V` after `0.5 ms`); slow droop `10us..50ms..DC <= 0.0293 V`; `D1..D7`, `DF1..DF9`, and `CMRR` regressions all `rc = 0`.
   - Honest caveats preserved: `05_SCM` supply watch on `TPS3808G12DRVR` live stock; `SENSE->RESET` `20 us` typ-only & sub-`0.80 V` `V_POR` non-guarantee explicitly retained.

3. **O03 — True Independent Integrated Energy Ledger (`O03_INDEPENDENT_ENERGY_LEDGER.json`)**
   - Eliminates `R1N-GPT-HW-01` tautological subtraction: independently integrates all 8 voltage sources, effective loads, physical passive/converter/subcircuit losses, and all capacitor + inductor energy deltas over `[30..50 ms]`, `[530..550 ms]`, and `[30..550 ms]` (`520.0 ms` actual dwell) on the unified `O01-C1 (80 ns) + O02` circuit (`5 us` + `2 us` diagnostic):
     - **Route A (`M01-A2`, `100 mW`)**: `5 us` `V_3V3_min = 3.107833 V`, `2 us` `V_3V3_min = 3.107442 V`; full `520 ms` `E_in = 60.14006 mJ`, independent residual = **`0.0025 uJ (0.0%)`** (`[30..50 ms]: 0.00011%`, `[530..550 ms]: 0.0%`).
     - **Route B (`M01-B`, `80 mW`)**: `5 us` `V_3V3_min = 3.110331 V`, `2 us` `V_3V3_min = 3.110331 V`; full `520 ms` `E_in = 55.346866 mJ`, independent residual = **`0.002 uJ (0.0%)`** (`[30..50 ms]: 0.0001%`, `[530..550 ms]: -0.0%`).
     - Preserved failures (`120 mW`, `180 mW M09`, Route B `100 mW`) and `detl_10us` all verified (`rc = 0`).

4. **O04 — Footprint Density Optimization & Cross-Window Delta (`O04_FOOTPRINT_OPTIMIZATION_AND_IMPACT_REPORT.json`)**
   - Formal 3-board `338`-FP baseline strictly separated from R1-L `04_ME` `196`-FP `PCB1` saturation study.
   - Net added FPs reduced by **`-11` FPs** (`Option 1: 2x TLV9002 + 2x MCP6567 + 2x BAS16DW + U40 TPS3808G12`): **Route A `+30` (`PCB1 +20, PCB2 +10` vs R1-N `+41`) / Route B `+26` (`PCB1 +16, PCB2 +10` vs R1-N `+37`)** (`Option 2` retaining `4x MCP6566`: `-9` FPs -> `+32 / +28`).
   - `04_ME` and `05_SCM` have **NOT** audited R1-O yet; `final_architecture_selected = false`.

## Reproducibility

```bash
python engineering/master_r5_r6_r3/ic01_r1o_closure/run_all_ic01_r1o_verify.py
```
