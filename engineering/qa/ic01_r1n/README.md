# ZYD HALO | IC01-R1-N-01 | ZYD-HALO-01-QA

Independent QA verification report for **EDA v3.2.7 (`374018b7`) Stage 1 Remaining Admission Evidence + `R1M-QA-EDGE-01/02` Deep Audit** and **Fixed R1-M Power Candidate (`933497ba`) Incremental Verification**.

## Separate Verdicts (Strictly Decoupled)

| Track | Pinned Candidate | Independent QA Verdict | Blocking Items |
|---|---|---|---|
| **EDA v3.2.7 (Q01 + Q02)** | `374018b7` | **`RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY`** (NOT self-activated) | None for Stage 1 isolated POSIX/WSL2 (`EDGE-01`=`P2_LOW`, `EDGE-02`=`INFO_LOW`). Windows prod `BLOCKED`, real power-loss `NOT_RUN`, Stages 2–7 `BLOCKED`. |
| **Power R1-M (Q03)** | `933497ba` | **`REJECT_JOINT_ADMISSION_REWORK_REQUIRED`** | `R1M-GPT-HW-01` (**P0**), `R1M-GPT-HW-03` (**P0**), `R1M-GPT-HW-02` (**P1**), `R1M-GPT-HW-04` (**P1**), `R1M-GPT-HW-05` (**P1**). |

## Key Evidence Highlights

1. **Q01 Offline Self-Contained Verification Kit** (`offline_v327_verify_kit/`):
   - Verified `10/10` runtime module SHA-256, bundle digest `6cedf862...`, WSL2 KiCad 9.0.9 dependency fingerprint `d1cd846e...`, `0` `os.ftruncate()`, `0` private-key primitives.
   - Passed `verify_v327_offline.py` (`rc=0`, `all_checks_passed=true`) on **both** WSL2 POSIX + KiCad 9.0.9 (all 7 real CLIs reject barrier with `rc=3`, 0-byte write) and Native Windows 11 NTFS (`PROOF-04` + Windows prod block `rc=3`).
2. **Q02 `R1M-QA-EDGE-01` & `R1M-QA-EDGE-02`**:
   - `EDGE-01`: Fail-closed 100% (all 7 KiCad 9.0.9 CLIs block `rc=3`, 0-byte target write), cleanly recoverable (`recover_replay_ledger_crash_state` `rc=0`, post-recovery CLI apply `rc=0`), unreachable in production (`PROOF_MISSING`). Re-evaluated **`P2_LOW`** (non-blocking for Stage 1 isolated POSIX/WSL2).
   - `EDGE-02`: `0` runtime CLI callers across all 10 runtime modules / 7 CLIs; `SYNC_PENDING` & fail-closed `rc=3` unaffected. Re-evaluated **`INFO_LOW`** (non-blocking).
3. **Q03 R1-M Power Native `ngspice-42` Verification (`933497ba`)**:
   - **`R1M-GPT-HW-01` (P0)**: Standalone `M01-A2 (100 mW)` holds `3.1406 V` over true `500 ms` dwell (`30..530 ms`), but adding `M02-B2`'s `10.2 mW` or `2.75 mA` quiescent loss hits `I_CL = 38.10 mA` (`-0.038104 A`) and **collapses `V3V3` to `-0.0131 V` (`0 V`)**. `M01-B (80 mW) + 10.2 mW` holds `3.1384 V`.
   - **`R1M-GPT-HW-03` (P0)**: `M03` slow droops (`100 us / 1 ms / 5 ms`) produce dangerous releases (`2.675 / 2.810 / 2.810 V`) and actively drive `OPT_EN` (`2.723 / 2.733 / 2.733 V`) and `SDMODE_R` (`1.020 / 1.021 V`).
   - **`R1M-GPT-HW-02/04/05` (P1)**: `470 ms` / `70 ms` dwell mismatch, unguaranteed `U40 TPS3897A` `C_CT = 2.2 nF` typical formula, and `192 kOhm` (`-11.0321 mA FAIL` @ `50 mV/us`) vs `189 kOhm` parameter split all independently confirmed.

## Deliverables
- `SIGNOFF.json`
- `R1N_FIXED_INPUT_INDEX.json`
- `R1N_EDA_REMAINING_ADMISSION_MATRIX.json`
- `R1N_POWER_R1M_VERIFICATION_MATRIX.json`
- `R1N_FOLLOWUP_ACCEPTANCE_CHECKLIST.json`
- `R1N_VERIFICATION_EVIDENCE.json`
- `R1N_NATIVE_EXECUTION_LOG.txt`
- `offline_v327_verify_kit/`
- `test_ic01_r1n_deliverables.py`
