# ZYD HALO `IC01-R1-M-01` — Independent QA Verification of HALO EDA Executor v3.2.7

- **Execution Window**: `ZYD-HALO-01-QA` (`agent/qa-02`, PR #11 OPEN)
- **Tested Candidate**: `HALO EDA Executor v3.2.7` @ `374018b7bfbea621a95bfebc5d33f70ca6fcb2b9` (`SIGNOFF.json` blob `1a3aed3c74c74a0af0d2c6c454a4946035298ca1`)
- **Baseline Failed Candidate**: `v3.2.6` @ `c51f9415c79f1afb8b3e1d0a0587782ad4c24cff`
- **Stage 1 Independent QA Recommendation**: **`RECOMMEND_STAGE1_SCOPED_ADMISSION_POSIX_ISOLATED_ONLY`** (QA recommendation only; no self-authorization; Central/Owner approval required)

## Verdict Summary

| Item | Verdict | Scope / Notes |
|---|---|---|
| `R1K-EDA-PROOF-01` | **`PASS_SCOPED`** | POSIX/WSL2 ext4 + KiCad 9.0.9; 0 `os.ftruncate()`, all 6 barrier-guarded proof-commit stages & fresh subprocesses verified; real physical power-loss `NOT_RUN`. |
| `R1K-EDA-PROOF-02` | **`PASS_SCOPED`** | POSIX/WSL2 & Windows NTFS; stacked Stage-2 replace + cleanup EIO propagated (`rc=3`, `proof_state_uncertain=True`), prior proof preserved & recovered. |
| `R1K-EDA-PROOF-03` | **`PASS_SCOPED`** | POSIX/WSL2 + 7 KiCad 9.0.9 CLIs; ledger durability & `pending_commits` enforced before checkpoint recovery, mutual-pending & `SYNC_PENDING` verified. |
| `R1K-EDA-PROOF-04` | **`PASS_SCOPED`** (isolated) / **`BLOCKED`** (Windows prod) | Native Windows 11 NTFS (`Python 3.14.6`): isolated atomic proof commit & `FlushFileBuffers` recovery verified; Windows production unconditionally `BLOCKED (rc=3)`. |
| Q03 Historical Regressions | **`PASS_SCOPED`** | Raw `36/38` preserved verbatim (`28/30` POSIX + `8/8` Windows NTFS); QA-isolated version-aware copy confirms `38/38` security assertions pass (`v326` L937 & `v325` L882-883 are version literals only). |
| Non-blocking QA Observations | Logged (`P2`/`INFO`) | `R1M-QA-EDGE-01` (pre-proof upgrade Stage-2 rollback metadata mismatch; strictly fail-closed & recoverable) and `R1M-QA-EDGE-02` (return-key consistency; strictly fail-closed). |
| Stages 2–7 / Prod / DEC-11 / Physical Power-Loss | **`BLOCKED` / `NOT_RUN`** | Strictly excluded from Stage 1 recommendation; unchanged governance baselines preserved. |

## Reproduction Commands
1. Deliverable & evidence consistency tests (Windows or WSL2):
   `python -m unittest discover -s engineering/qa/ic01_r1m -v`
2. Independent Q01 parity (v3.2.6 vs v3.2.7):
   - WSL2 POSIX: `PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1m/qa_r1m_q01_parity.py posix /tmp/q01_posix.json`
   - Windows NTFS: `python engineering/qa/ic01_r1m/qa_r1m_q01_parity.py windows %TEMP%\q01_win.json`
3. Independent Q02 & Q04 adversarial suite:
   - WSL2 POSIX: `PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1m/qa_r1m_q02_q04_adversarial.py posix /tmp/q02_posix.json`
   - Windows NTFS: `python engineering/qa/ic01_r1m/qa_r1m_q02_q04_adversarial.py windows %TEMP%\q02_win.json`
