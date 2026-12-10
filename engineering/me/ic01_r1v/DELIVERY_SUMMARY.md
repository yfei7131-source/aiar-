# IC01-R1-V-04 (04 ME) — Delivery Summary

- **Task**: `IC01-R1-V-04` (`DEC-107`, under `DEC-103..110`)
- **Fixed Authority Contract**: `92b378818bc4a723480d3fed331c60d6405ebfd7` (`Blob 7a5335134c75b76046ae9ef2d48a48ec3ccaf4b1` — `MATCH`)
- **Fixed 00 R1-U Input**: `c556216f2f7717f63d7bc86a091b681c5fa02a6a` (zero consumption of dynamic R1-V HEAD)
- **Fixed Parent Commit**: `b54a45ed21193ff29a3e6ce09d01eac3d0c71288` (`agent/me-02`)
- **Overall Mechanical Verdict**: **`REWORK`**

## Key Verified Engineering Findings

### 1. V0 — Same-Version Entity, Courtyard & Z-Stack Reconciliation
- **Exact Entity Separation**: Formal `1db37ef3` = `338` (`183/139/16`) | R1-L isolated = `351` | `ME_R1Q` Opt1 RB = `367` | **C2** = `376` (`212/148/16`), **`377` (`213/148/16`) WITH mandatory `C_U41_VDD`** | **C3** = `372` (`210/146/16`), **`373` (`211/146/16`) WITH mandatory `C_U41_VDD`**.
- **`C_U41_VDD` Triggered Proof**: `C_U19_VDD` sits at `PCB1 B.Cu (37.40, 4.80)`; any legal `0.80 mm` `U41` placement in `B.Cu Z2 (x <= 31.5)` is `>= 7.050 mm` (nominal `11.41 mm`) `>> 2.0 mm` → **`C_U41_VDD` is geometrically mandatory**.
- **Precision `0402` Audit**: True precision `0402` (`Yageo RT0402`, IPC `1.64×0.72 = 1.1808 mm²`) total = **`36`** (`20` PCB1 + `16` PCB2), giving **`+11.059 mm²`** vs `ME_R1Q` (`16` servo upgraded) and **`+34.675 mm²`** vs Formal `1db37ef3` (vs `00_MASTER`'s rough `"24x 0402 / +19.2 mm²"`).
- **`U40 / U41` `2.40×2.40 mm` Courtyard REJECTED**: Pinned `TI_TPS3808_SBVS050.pdf` (`DRV0006A` copper span `2.400 mm`, NSMD mask `2.540 mm`) and `TI_BQ25170_SLUSDJ8A.pdf` + formal `U19` (`DSG0008A` copper span `2.450 mm`, NSMD mask `2.590 mm`) prove `2.40 mm` physically chops `0.050 mm` off `U41` copper pads and violates NSMD mask on both. Legal minimum is anisotropic **IPC-7351 Level C (`2.60×2.30` & `2.65×2.30 mm`)**.
- **`TLV9024RUCR / TLV9034RUCR` (`RUC0014B`) `UNKNOWN` Fields**: Primary TI `4229870` PDF is NOT bundled in frozen repo commits → exact outer copper pad span, exact mg mass, and JEDEC `R_theta_JA` remain **`UNKNOWN`**.

### 2. V1 — Native KiCad 9.0.9 + FreeCAD 1.1.3 3D B-Rep Space & 0.40 mm Ordinary-TH DFM
- **Tier-0 FALSIFIES `00_MASTER U2` Z3 Witness**: `U_CMP_R_RUC @ (35.145, 2.05)` directly plugs `H_MK1_ACOUSTIC @ (35.15, 2.10)` (`center_dist = 0.050 mm`, `100%` of `Ø0.90 mm` bore = **`0.254469 mm³`** & **`1.478228 mm³`** of `Ø2.20 mm` B.Cu silicone gasket hard 3D collision in OCC 7.9.3!). Real `TAIL_FPC_10P_R` gap is **`0.700 mm`** nominal (NOT `0.750 mm`), giving `0.300 mm` nominal / `+0.070 mm` linear WC.
- **Tier-1 Exact Continuous MILP (Unrepacked Formal Anchors)**: `PCB1 B.Cu Z3` with `H_MK1_ACOUSTIC` restored is **PROVEN INFEASIBLE** even for bare `2.10×2.10 mm` body at `c = 0.00 mm`. Conversely, `U40 + U41` anisotropic **IPC Level C (`2.60×2.30` & `2.65×2.30`) rotated 90°** IS feasible on unrepacked `Z2` at `c = 0.05 mm` without illegal `2.40 mm` shrinking (while IPC Level B is infeasible at `c = 0.00 mm`).
- **Tier-2 Full Both-Sides Controlled Passive-Repack (`c = 0.05 mm`)**:
  - **`PCB2` (`30.0 × 7.4 mm`)**: **C2 `148/148` & C3 `146/146` PASS 100%** (`min_gap = 0.050000 mm`, FreeCAD 1.1.3 3D = `0.00000 mm³` clash, `H_MK2_ACOUSTIC` clear) — strictly **CONDITIONAL** on DFM & electrical.
  - **`PCB1` (`42.0 × 7.8 mm`)**: All `7/7` new ICs/discretes (`U40`, `U41`, `U_CMP_R_RUC`, `U_SRV_R`, `Q_U41`, `D_VDD_OR1/2`) placed with `0.00000 mm³` 3D clash & `H_MK1_ACOUSTIC` clear, BUT **`28` unplaced `0201`s (C2-377) / `26` unplaced (C3-373)** (`24/22` w/ formal `0201`s) → **`FAIL_UNDER_FIXED_NON_RC_ANCHOR_MODEL` (NOT claimed as global infeasibility)**.
  - **`PCB3` (`17.0 × 7.4 mm`)**: `16/16` unchanged (`PASS_INHERITED`).
  - **STEP Reload Verification**: `HALO_R1V_C2_Isolated_Assembly.step` (`345` solids, `2073.7 mm³`) & `HALO_R1V_C3_Isolated_Assembly.step` (`343` solids, `2073.554 mm³`) both reloaded cleanly in FreeCAD 1.1.3.
- **0.40 mm-Pitch Ordinary Through-Hole (NO POFV / NO HDI) DFM**: **FAIL** across both boards — `0` traces between pads (`0.200 < 0.2286 mm`), `0.125 mm` stencil `AR = 0.554 < 0.66` FAIL (requires `0.08–0.10 mm` + AXI), formal `0.30/0.50 mm` via HARD FAIL, non-POFV `+0.60 mm` dog-bone halo violates `0.05 mm` neighbor clearance, exceeds `PCB2` edge (`U_CMP_L_RUC`, `U_SRV_L`), collides with **`26 / 16 / 8 / 12`** opposite-layer `F.Cu` pads, and violates `>= 1.2–1.5 mm` hot-air BTC rework keepout.

### 3. V2 — Same-Version Weight & Thermal Matrix
- **Mass Delta Correction**: True catalog delta vs `ME_R1Q` = **`+0.0220 g` (C2-377)** / **`+0.0208 g` (C3-373)** (`> 10×` `00_MASTER`'s `+0.002 g`).
- **`W1_TR90 + PACK-142` (+8% ONCE)**: C2-377 `A0 = 39.1134 g`, `AR 6g = 38.5071 g`, `7g = 39.5871 g`, `8g = 40.6671 g`; C3-373 `A0 = 39.1121 g`, `AR 6g = 38.5058 g`, `7g = 39.5858 g`, `8g = 40.6658 g` (`W0_SLA` & `PACK-149` mutually exclusive in `V2_SAME_VERSION_WEIGHT_THERMAL_LEDGER.csv`).
- **Thermal Losses (Bound to `c556216f` U1 520 ms `ngspice42`)**: Route B 80 mW 4-channel loss sum = **`25.257 mW` (C2; `P_in - P_load = 25.233 mW`)** / **`25.121 mW` (C3; `P_in - P_load = 25.096 mW`)** (`U4/U5 LP5907 = 14.877 mW`), quiescent `4-active = 2.5923 mW`, `1-active/3-blocked = 2.9360 mW (C2) / 2.7394 mW (C3)`.
- **Physical Gates**: `G13/G16` weighing, `G26` `<= 41 °C` wear thermal test, and `G17/G29/G32/G33` remain **`NOT_RUN`**; `C2/C3` electrical gates remain **OPEN / UNPASSED**.
