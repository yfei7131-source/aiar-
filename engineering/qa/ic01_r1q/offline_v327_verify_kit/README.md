# HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v4.0)

Closes `R1P-GPT-QA-01`, `R1P-GPT-QA-02`, `R1O-GPT-QA-01`, and `R1N-GPT-QA-01`.
**Zero modifications** to the 10 governed v3.2.7 runtime modules, their hashes, or bundle `6cedf8629c57a3a91c1b8dd13c6b5324c786416f85c488f5ff266eb55e3c14380`.

## Pinned External Authoritative 7-CLI Contract Baseline (`R1P-GPT-QA-01`)
- Source Commit: `0a916174ff429af057d86a3bc305a58a90b847d8`
- Source File: `engineering/qa/ic01_r1p/offline_v327_verify_kit/FROZEN_7CLI_CONTRACT.json`
- Pinned Git Blob SHA-1: `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`
- Pinned SHA-256: `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`

`verify_v327_offline.py` verifies `FROZEN_7CLI_CONTRACT.json` against BOTH pinned external digests AND the exact 7 unique authoritative CLI IDs (`1_v3_apply` .. `7_sipi_router`), rejecting duplicates, missing/unknown/extra CLIs, or tampered contract specs.

## Independent Traceable Actual Fault-Path Binding (`R1P-GPT-QA-02`)
For each of the 7 CLIs under the injected checkpoint durability barrier (`<checkpoint>.durability.committing`, `phase=PROOF_COMMIT_DIR_FSYNC_PENDING`):
1. Runs the genuine un-instrumented CLI subprocess (`rc=3`, structured JSON parse, exact `failure_code=REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED`, `0` output files, unchanged target/ledger/checkpoint SHA-256).
2. Runs a secondary read-only in-memory call-stack observer subprocess (zero runtime edits) capturing live Python call frames + the per-run injected barrier `commit_id` echoed back from `ReplayLedgerError.detail["proof"]["commit_id"]`.
3. Synthesizes `observed_fault_path` strictly from live call frames + invoked script/subcommand (NEVER echoing `expected_fault_path` from the contract) and verifies exact match against the authoritative fault path.
4. Runs a live wrong-permission counterexample (`rc=1`, distinct auth `failure_code`) and ALL 7 fault-free legitimate positive controls (`rc=0`, real output files, ledger mutated, source target unchanged).

## Exit-Code Contract (Zero Default-True Aggregation)
- `0` (`PASS`): Every required check explicitly `status=="PASS"` AND `pass is True`.
- `1` (`FAIL`): Any check failure, duplicate/missing/unknown CLI, tampered contract digest, wrong/missing/untraced fault path, wrong failure_code, missing field, wrong fingerprint, or digest mismatch.
- `2` (`PARTIAL`): Zero failures/blocks, >= 1 `NOT_RUN` (e.g., `pcbnew` unavailable on POSIX).
- `3` (`BLOCKED`): Missing runtime/fixture/contract or wrong OS for requested profile.

## Central Independent Replay Commands
- **WSL2 / POSIX + KiCad 9.0.9**:
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1q/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1q/offline_v327_verify_kit -p "test_offline_kit_contract.py" -v
  ```
- **Native Windows 11 NTFS**:
  ```powershell
  $env:PYTHONDONTWRITEBYTECODE="1"
  python engineering\qa\ic01_r1q\offline_v327_verify_kit\verify_v327_offline.py --profile windows_ntfs
  python -m unittest discover -s engineering\qa\ic01_r1q\offline_v327_verify_kit -p "test_offline_kit_contract.py" -v
  ```

## Explicit Boundaries (Unchanged)
- Real physical power-loss: `NOT_RUN`
- Windows production deployment: `BLOCKED`
- Stages 2–7 / INFRA / `formal_routing_authorized`: `BLOCKED` / `false`
