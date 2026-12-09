# HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v4.2)

Closes Central defects `R1R-GPT-QA-01` (`CE-01`/`CE-02`), `R1R-GPT-QA-02` (`CE-03`/`CE-04`), and retains `R1Q-GPT-QA-01/02/03`, `R1P-GPT-QA-01/02`, `R1O-GPT-QA-01`, `R1N-GPT-QA-01`.
**Zero modifications** to the 10 governed v3.2.7 runtime modules, bundle `6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`, or external authoritative `FROZEN_7CLI_CONTRACT.json` (Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, SHA-256 `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`).

## Contract v4.2 Remediation (`R1R-GPT-QA-01` & `R1R-GPT-QA-02`)
- **`CE-01` & `CE-02` (`R1R-GPT-QA-01`)**: Replaced subsequence matching with **exact complete legal call-chain equality** per CLI (empirically captured from native WSL2 KiCad 9.0.9 on fixed v3.2.7), permitting at most one exact 4-frame `runpy` probe bootstrap prefix at indices `0..3`. Any duplicated frame (`CE-01`), inserted unrelated frame (`CE-02`), omitted frame, or reordered frame returns structured `FAIL`.
- **`CE-03` & `CE-04` (`R1R-GPT-QA-02`)**: Made `expected_fault_injection` **strictly mandatory** (`MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT` if omitted/`None`) with required `injection_source`, per-run `run_tx_id` (anti-replay), `checkpoint_path`/`checkpoint_sha256`, `ledger_path`/`ledger_sha256`, `barrier_path`/`barrier_sha256`/`barrier_commit_id`, and `target_sha256_by_cli`. Live `run_verification()` enables `verify_on_disk=True` to independently prove the real injected files and hashes exist on disk (rejecting `/tmp/forged` even if supplied in both context and observations).

## Exit-Code Contract
- `0` (`PASS`): Every required check explicitly `status=="PASS"` AND `pass is True`.
- `1` (`FAIL`): Any defect, counterexample, mismatch, replay, or wrong-type input.
- `2` (`PARTIAL`): Zero failures/blocks, >= 1 `NOT_RUN`.
- `3` (`BLOCKED`): Missing runtime/fixture/contract or wrong OS for requested profile.

## Central Independent Replay Commands
```bash
# WSL2 POSIX + KiCad 9.0.9
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1s/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1s/offline_v327_verify_kit -p 'test_offline_kit_contract.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1s/qa_r1s_ce01_ce04_before_after.py
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1s/qa_r1s_edge01_edge02_audit.py
```
