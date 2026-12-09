# ZYD HALO | IC01-R1-Q-01 | 01 QA Independent Verification Deliverables

- **Window**: `ZYD-HALO-01-QA` | **Branch**: `agent/qa-02` | **Parent HEAD**: `0a916174ff429af057d86a3bc305a58a90b847d8`
- **Pinned Inputs**: Central `9fc56230` (`881881a7` / `29871166`), R1-P MASTER `13c8d364` (`025e95fb`), R1-P QA `0a916174` (`0b8a9858` / `aa8eb969...`), EDA v3.2.7 `374018b7` (`1a3aed3c`). **14/14 verified**.

## Separate Track Verdicts
1. **QQ1 (R1-P Power Independent `ngspice-42` Verification — 29/29 runs `rc=0`)**: **`REWORK_SCOPED_R1P_GPT_HW_01`**
   - Same-version `A100` (`3.107607 V`, full-res & archived-cadence residual `0.0007 µJ` at `5 µs` / `0.0002 µJ` at `2 µs`, `0.000 mV` convergence delta) and `B80` (`3.110132 V`, residual `0.0015 µJ`) 520 ms runs: **`PASS_MODEL_SCOPED`**.
   - `P02-C2` (`40..600 ns` max `9.659 mA < 10 mA` at `50 mV/µs`, 4-branch `0/27/60 °C` worst `2.714 mA`, `Iq = 2.5759 / 3.8528 mW`, CCF TB7 `-0.517 µA`) and `P03` (`U40` POR `13.32..29.93 ms`, `VPOR`, slow droop `<= 29.6 mV`, `DET 0.30 µs`, `D1..D7`, `DF1..DF9`, `CMRR 50 dB` corners): **`PASS_MODEL_SCOPED`**.
   - **`R1P-GPT-HW-01` (`215 mW` Dual-Battery `DET_L` Route B `1.055149 V` Anomaly)**: **`REWORK_REQUIRED`** — QA 3-way native `ngspice-42` probe proved BOTH (a) `p04_reg_detl_10us_route_a/b.cir` open `S_rr + S_lr` leaving back cells `RB+LB (76.2 mA)` instead of true left-arm detach `RB+RR (96.6 mA)`, AND (b) under `RB+LB (76.2 mA)` at `215 mW`, Route B (`LP5907` LDO, `80.20 mA > 76.2 mA`) physically collapses to `1.055149 V` while Route A holds `3.01824 V` with only `1.02 mA` (`1.3%`) headroom; under true `DET_L` `RB+RR (96.6 mA)`, Route B holds `3.065757 V` (`80.20 mA < 96.6 mA`).
   - **Guarantee & Physical Boundaries Preserved**: TI `SBOS966` low-OD `10/20 mV` `tpd` max guarantee **`BLOCKED`** (never typical-as-max); `D08-B` **`UNAPPROVED`**; `35 ms` FW startup **`UNFROZEN`**; `M09` **`FAIL`** retained; `T02` **`OPEN`**; `CMRR / DET / Cell / SOA` physical bench **`BLOCKED`**.
2. **QQ2 (`R1P-GPT-QA-01` & `R1P-GPT-QA-02` Reproduction + Contract v4.0 Closure)**: **`CLOSED_VERIFIED_PASS`**
   - Live-reproduced BOTH defects on pinned R1-P verifier (`4/4` repros `True`).
   - Contract v4.0 pins external authoritative `FROZEN_7CLI_CONTRACT.json` SHA-256 (`aa8eb969...`) + Git blob (`0b8a9858...`) + exact 7 unique CLI IDs, and independently derives `observed_fault_path` from live read-only Python call-stack traces + per-run barrier `commit_id` (zero contract echo).
   - Verified `20/20 PASS (rc=0)` on native Windows 11 NTFS AND `20/20 PASS (rc=0)` on native WSL2 KiCad 9.0.9 (including 7/7 negative binding + wrong-permission counterexample + 7/7 fault-free positive controls).
3. **QQ3 (EDA v3.2.7 Central Offline Kit & Stage 1 Admission Evidence)**: **`RECOMMEND_STAGE1_ADMISSION_SCOPED_POSIX_WSL2_KICAD909`** (`self_activated_by_qa=false`)
   - Zero modifications to 10 governed v3.2.7 runtime modules / bundle `6cedf862...`.
   - POSIX/WSL2 KiCad 9.0.9 vs Windows 11 NTFS strictly separated; raw `36/38` vs QA `38/38` strictly separated; `EDGE-01` 5-timepoint & `EDGE-02` (`0` runtime callers) preserved; physical power-loss `NOT_RUN`; Windows prod / Stages 2–7 / INFRA `BLOCKED`.

## Independent Central Replay Commands
```bash
# WSL2 POSIX + KiCad 9.0.9
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1q/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1q/offline_v327_verify_kit -p 'test_offline_kit_contract.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1q -p 'test_ic01_r1q_deliverables.py' -v
```
