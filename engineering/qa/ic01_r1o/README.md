# ZYD HALO | IC01-R1-O-01 | ZYD-HALO-01-QA

Independent QA verification of **Fixed R1-N Power (`4fae4ff9`)**, closure of **`R1N-GPT-QA-01` & `R1N-GPT-QA-02`**, and **EDA v3.2.7 (`374018b7`) Stage 1 Remaining Admission Evidence**.

## Separate Verdicts (Strictly Decoupled)

| Track | Pinned Input | Independent QA Verdict | Key Findings |
|---|---|---|---|
| **R1-N Power (OQ1)** | `4fae4ff9` | **`CONDITIONAL_MODEL_PARTIAL_CLOSURE_REWORK_REQUIRED`** | 21/21 native `ngspice-42` repros `rc=0`; Route A `100 mW` (`3.1085 V`) & Route B `80 mW` (`3.1110 V`) 520 ms dwell + `5 µs`/`2 µs` convergence verified; N03 slow-droop `<=0.0293 V` verified. **OPEN/BLOCKED**: `R1N-GPT-HW-01` (`+0.1918 mW` uncounted ideal sources + subtraction ledger), `TPD-01` (`80 ns @ 50 mV/µs = -14.9661 mA FAIL` vs non-spliceable `40 ns`), `HW-04` (`U40 SLVSB08` typ-only), plus physical `CMRR/DET/SOA/T02/M09`. |
| **QA Verification Entry & Sampling (OQ2 + OQ3)** | `engineering/qa/ic01_r1o/` | **`CLOSED_VERIFIED_PASS`** | `R1N-GPT-QA-01` closed with strict Contract v2.0 (`PASS/FAIL/PARTIAL/BLOCKED` ↔ `rc=0/1/2/3`, 7/7 tests PASS on both WSL2 KiCad 9.0.9 & Windows 11 NTFS); `R1N-GPT-QA-02` closed with 5-timepoint unmixed hash audit (`t0/t1/t1b/t2/t3`). |
| **EDA v3.2.7 Stage 1 (OQ4)** | `374018b7` | **`RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY`** (NOT self-activated) | 10/10 module SHA-256 & bundle `6cedf862...` untouched; WSL2 KiCad 9.0.9 (7/7 CLIs `rc=3`, 0-byte write) & Windows NTFS (`PROOF-04` + prod block `rc=3`) separated; raw `36/38` vs QA `38/38` separated; real power-loss `NOT_RUN`; Windows prod & Stages 2–7 `BLOCKED`. |
