# ZYD HALO｜IC01-R1-M-00｜Isolated Power Architecture Candidate (`00_MASTER`)

- **Governance**: `NOT FROZEN / NOT FOR FAB`｜`formal_routing_authorized = false`｜`verdict = CONDITIONAL`
- **Branch**: `agent/master-r5-r6-r3` (PR `#14` stays `OPEN`)
- **Starting HEAD**: `1db37ef340f7be0386f54af3e274f8d554732c5b`
- **Write Scope**: Strictly isolated inside `engineering/master_r5_r6_r3/ic01_r1m_closure/`; formal PCBs, copper (`bbb4ee3d`), formal BOM, DRU, `contracts/HARDWARE_INTERFACE.json`, `H00-B`, `R1-J`, `R1-K`, other windows, and `main` are 100% untouched.

## Summary of Native `ngspice-42` Verification (`M01`–`M04`)

| Task | R1-L Defect(s) | Exact QA Repro | R1-M Model Result | Honest Status |
|---|---|---|---|---|
| **M01** | `R1L-HW-WINDOW-100MW-01` (P0) | `-0.019037 / -0.022470 / -0.032675 V` @ 200 ms | `M01-A2` (`TPS62A01` 1.8V buck reuse, unchanged `38.1 mA` `I_CL`): **`3.1406 V`** @ 100 mW / **`3.1378 V`** @ 105 mW (`500 ms` steady state). `M01-B` (existing `LP5907`): true ceiling `95 mW` -> recommend `<= 80 mW` (`3.1432 V` @ `500 ms`). `120 / 180 mW` honestly FAIL. | `CANDIDATE_CLOSED_IN_MODEL` (awaits Owner `D08-B`, `04_ME`, `05_SCM`, `T02`) |
| **M02** | `R1L-HW-K03D-CHATTER-01` (P0), `R1L-HW-K03D-TPD-01` (P1) | `146.7–1286.7 kHz` chatter; `-25.2..-139.7 mA` (`250–600 ns`), `-52.5 mA` (`50 mV/µs`) | `M02-A` (`-196.4 mA`) & `M02-C` dedicated ICs (`-71.6..-176.8 mA`) ruled out. `M02-B2` (`TLV9061` linear servo + ultra-fast comparator): **`0.0 kHz` DC chatter**, **`0.0226 V`** step settle, **`-4.37 mA`** @ `40 ns` / **`-9.79 mA`** @ `80 ns` (`24 mV/µs`), **`-4.69..-5.05 mA`** across `0..60 °C`. | Chatter: `CANDIDATE_CLOSED_IN_MODEL`; `t_PD`: `RESIDUAL_BLOCKED` (no in-stock low-cost OD SC70-5 guarantees `<= 40–80 ns` @ `10 mV OD`; `ME/SCM/Iq` trade-off) |
| **M03** | `R1L-HW-K02B-CH2-01` (P1), `POR-01` (P1), `VPOR-01` (P2) | `0.0324 V` false trip; `41.371 ms` POR; `2.8667 V` async glitch | `CH2-01`: **`3.0919 V`** (`47.5k/52.3k` + `1k/2.2nF` on `Ch1 IN1-`). `POR-01`: **`20.682 ms`** dual / `9.133 ms` U40 (`C_CT=2.2 nF`). `VPOR-01`: real `V_POR=0.80 V` + `BAT54CW` OR -> **`0.7168 V`** peak / **`0.0324 V`** settled. All `D1–D7`, `DF1–DF9`, `60/54/50 dB` PASS; ultra-slow `>= 100 µs` droop @ `3.00 V` transparently logged. | `CANDIDATE_CLOSED_IN_MODEL` (awaits `01_QA`, `02_FW`, `04_ME`, `05_SCM`, bench `CMRR`) |
| **M04** | System Evaluation & Trade-off | Integrates `04_ME` (`3a339995`) & `05_SCM` (`91e70023`) | Compares `Package P1` (`M01-B <=80mW + M03`) vs `Package P2` (`M01-A2 100mW + M02-B2 + M03`) on `R1L-ME-SAT-01` (`196 FPs`) and `05_SCM` baseline (`¥3,160.90` Lab / `¥3,238.60` AXI after `-¥120.55` savings, `0/5` RFQs). | `OWNER_DECISION_REQUIRED` |

## Independent Reproduction

```bash
# Fast evidence & governance integrity verification (reads generated JSONs & SPICE logs):
python engineering/master_r5_r6_r3/ic01_r1m_closure/run_all_ic01_r1m_verify.py

# Full native ngspice-42 re-execution from scratch (WSL2 ngspice-42):
python engineering/master_r5_r6_r3/ic01_r1m_closure/run_all_ic01_r1m_verify.py --run-spice
```
