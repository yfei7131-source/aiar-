# ZYD HALO | IC01-R1-P-01 | ZYD-HALO-01-QA

Independent QA verification of **Fixed R1-O Power (`de4ac840`)**, closure of **`R1O-GPT-QA-01` (7-CLI pre-frozen `failure_code` binding + 7/7 fault-free positive controls)**, and **EDA v3.2.7 (`374018b7`) Stage 1 Remaining Admission Evidence**.

## Separate Track Verdicts

| Track | Pinned Input | Independent QA Verdict | Highlights |
|---|---|---|---|
| **PQ1｜Fixed R1-O Power** | `de4ac840` | **`CONDITIONAL_MODEL_PARTIAL_CLOSURE_REWORK_REQUIRED`** | 22/22 native `ngspice-42` repros `rc=0`; Route A `100 mW` (`3.107833 V`, `0.0025 uJ`) & Route B `80 mW` (`3.110331 V`, `0.0020 uJ`) confirmed; O01 80 ns `-7.3875 mA` (0 °C) & 150 ns `-22.4515 mA` FAIL & `7.2136 mW` Iq confirmed; **QA pinpointed exact root cause of Route A `2 µs` `+276.61 uJ` anomaly**: `TPS62A01_1V8_R1M` (`halo_ic01_r1m_portable.lib:L47-50`) negative resistance (`-0.300 Ω` vs `+0.275 Ω`) excites `33.9 kHz` LC oscillation (`12.64 mV` pp) + `max(0, i(V_isw))` rectification (`bk18_err = +0.5218 mW`, `bk3_err = 0.0000 mW`). `R1O-GPT-HW-01`, `R1N-GPT-HW-01`, and physical `CMRR/DET/SOA/T02/M09` remain OPEN/BLOCKED. |
| **PQ2｜7-CLI Binding & Positive Control (`R1O-GPT-QA-01`)** | `engineering/qa/ic01_r1p/` | **`CLOSED_VERIFIED_PASS`** | Pre-frozen `FROZEN_7CLI_CONTRACT.json` (`aa8eb9698366...`) verified: **7/7 real KiCad 9.0.9 CLIs** return `rc=3`, parsed JSON, EXACT `failure_code=REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED`, 0 outputs, unchanged target/ledger/checkpoint hashes; live wrong-permission counterexample returns `rc=1` / `AUTH_OPERATION_OUT_OF_SCOPE`; **7/7 fault-free positive controls** pass `rc=0` with verified outputs (`247..603 KB`) & mutated ledgers; Contract v3.0 `12/12 OK` on both Windows 11 NTFS and WSL2 KiCad 9.0.9. |
| **PQ3｜EDA v3.2.7 Stage 1 Evidence** | `374018b7` | **`RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY`** (NOT self-activated) | 10/10 module SHA-256 & bundle `6cedf862...` untouched; `EDGE-01` 5-timepoint invariants all TRUE; `EDGE-02` AST `runtime_cli_caller_count = 0`; raw `36/38` vs QA `38/38` separated; real physical power-loss `NOT_RUN`; Windows prod & Stages 2–7 `BLOCKED`. |
