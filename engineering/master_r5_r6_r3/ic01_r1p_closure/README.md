# ZYD HALO｜IC01-R1-P-00｜ZYD-HALO-00-MASTER Joint High-Integration Power Closure

> **Governance**: `verdict = CONDITIONAL` · `NOT FROZEN / NOT FOR FAB` · `formal_routing_authorized = false` · `final_architecture_selected = false` · `D08-B UNAPPROVED` · `35 ms interface UNFROZEN` · `38 formal gates = 6 PASS / 29 OPEN / 1 CONDITIONAL / 1 FAIL / 1 BLOCKED`.
> **Write Boundary**: Exclusively under `engineering/master_r5_r6_r3/ic01_r1p_closure/` from parent HEAD `de4ac840a319fb5150e04a3e9730ec09775adf04`.

## Summary of P01–P04 Native `ngspice-42` Verification

- **P01 (`P01_HIGH_INTEGRATION_ENVELOPE_AND_DELTA.json`)**:
  - Catches & corrects invalid R1-O `MCP6567T-E/MF` suffix (no 8-DFN exists in `DS22143`; only 8-MSOP `1.10 mm` / 8-SOIC `1.75 mm`).
  - **P01 Option 1** (`2x TLV9002SIRUGR` `0.40 mm` + `2x TLV9022DSGR` `0.80 mm` + reuse `D_PD` w/ `BAS16LP-7` `0.50 mm` + `P02-C2` deletes 12 existing `Q_n` support FPs + `U40 TPS3808G12DRVR` deletes 3 passives + `BAT54CT-7-F` `0.85 mm` + `MMBT3904LP-7` `0.50 mm` + `OPA2333PIDSGR` `0.80 mm`): **Route A `+16` (`PCB1 +13 / PCB2 +3`) / Route B `+12` (`PCB1 +9 / PCB2 +3`)** vs R1-N `+41 / +37` (`-25` FPs).
  - **P01 Option 2** (retaining existing BOM `4x MCP6566T-E/LT`): **Route A `+18` (`+14/+4`) / Route B `+14` (`+10/+4`)**.
  - Explicitly unaudited by `04_ME` & `05_SCM` (no self-certification of `R1L-ME-SAT-01` or `<= ¥3,000`).

- **P02 (`P02_LOW_OD_TPD_AND_QUIESCENT_CLOSURE.json`)**:
  - Reproduces R1-N `N02-C1` (`-15.0008 mA`) and R1-O `O01-C1` (`80 ns = -7.9193 mA`, `150 ns = -22.4468 mA FAIL`, `3.80 V Iq = 7.2136 mW`).
  - Unified single-version **`P02-C2` (active-low direct PNP turn-off, `80 ns`)**: `0.0 kHz` DC chatter (`40/100/250 mA`), `0.0472 V` step settle, `0/27/60 C` 4-branch `TB6 @ 50 mV/us <= -2.4619 mA` (`<< 10 mA`), shared-VCC dual CCF leak `-0.431 uA`, `TB7 = -0.517 uA`.
  - **4-branch `3.80 V` full-circuit quiescent power**: cut from R1-O **`7.2136 mW`** -> **`3.8528 mW`** (Opt 2 `MCP6566`, `-46.6%`) / **`2.5759 mW`** (Opt 1 `TLV9022DSGR`, `-64.3%`).
  - `R1L-HW-K03D-TPD-01` & `R1O-GPT-HW-01` remain honestly **`BLOCKED`** for physical `10/20 mV` low-OD guarantee.

- **P03 (`P03_U40_POR_VPOR_SAFETY_REGRESSIONS.json`)**:
  - Separates cold-boot ramp (`0.885..0.907 ms`) vs `SUPERVISOR_REAL_VPOR_R1M` post-threshold delay (`12.43/20.73/29.02 ms = 1.036x` `SBVS050` `12/20/28 ms` due to `40 ohm / 10k` open-drain release point `n_st = 0.514`).
  - `DET_L/R` fast-shed latency = **`0.3 / 0.3 us`** (`<< 6 us`); slow droops `<= 0.02955 V`; async `V_POR` `0.715 V -> 0.014 V`; sub-`0.80 V` non-guarantee retained; `D1..D7`, `DF1..DF9`, `CMRR` all `rc = 0`; `35 ms` FW unmask UNFROZEN.

- **P04 (`P04_ENERGY_CONVERGENCE_AND_COLLAPSE_LEDGER.json`)**:
  - Proves exact root cause of R1-O `A100mW` `2 us` `276.5763 uJ` residual (`33.9 kHz` `L_18-C_1v` zero-delay oscillation + unipolar `max(0, i(L_18))` clipping) and eliminates it via `TPS62A01_*_P04`:
    - **Route A (`100 mW`, `520 ms`)**: `5 us` `V_min = 3.107607 V`, res = **`0.0007 uJ`**; `2 us` `V_min = 3.107607 V`, res = **`0.0002 uJ`**!
    - **Route B (`80 mW`, `520 ms`)**: `5 us` `V_min = 3.110132 V`, res = **`0.0015 uJ`**; `2 us` `V_min = 3.110132 V`, res = **`0.0029 uJ`**!
  - Preserves historical R1-O unclamped FAIL evidence separately from new physically-clamped collapsed-zone FAIL evidence (`120/180 mW`, Route B `100/120/180 mW` all still FAIL `<< 2.80 V` with zero unphysical negative rail).
