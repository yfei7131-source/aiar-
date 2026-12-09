# HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v4.1)

Closes Central defects `R1Q-GPT-QA-01` (`CE-01`), `R1Q-GPT-QA-02` (`CE-02`/`CE-03`), `R1Q-GPT-QA-03` (`CE-04`/`CE-05`), and retains `R1P-GPT-QA-01`, `R1P-GPT-QA-02`, `R1O-GPT-QA-01`, `R1N-GPT-QA-01`.
**Zero modifications** to the 10 governed v3.2.7 runtime modules, their hashes, bundle `6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`, or external authoritative `FROZEN_7CLI_CONTRACT.json` (Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, SHA-256 `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`).

## Contract v4.1 Remediation Highlights (`CE-01` .. `CE-05`)
- **`CE-01` (`R1Q-GPT-QA-01`)**: Eliminated fallback to `auth["subcommand"]`. Actual `invoked_subcommand` is extracted strictly from live subprocess `argv` and must match the authoritative CLI subcommand; missing/empty/wrong/non-string subcommand returns structured `FAIL`.
- **`CE-02` & `CE-03` (`R1Q-GPT-QA-02`)**: Strictly requires `observed_exception_checkpoint_path` to be non-empty, match `<injected_barrier_path>` (minus `.durability.committing`), match any `stdout_checkpoint_path` (CLIs 1–6), match the independent `expected_fault_injection` record created by the harness, and remain consistent across all 7 CLIs.
- **`CE-04` (`R1Q-GPT-QA-03`)**: Replaced unordered `set()` checks with strict caller → callee ordered call-chain verification (`entry -> [delegate] -> halo_trust_core._verify_against_checkpoint -> halo_trust_core._load_and_verify_external_checkpoint_full`), requiring terminal raise-site frame match and rejecting reversed or partially inverted spoofed stacks.
- **`CE-05` (`R1Q-GPT-QA-03`)**: Total defensive type validation (`type(x) is ...`, validating list elements before any string/set operations) — unhashable dicts/lists, ints, `bool`-as-`int`, or `None` always return structured `FAIL` (`rc=1`), NEVER raising uncaught `TypeError`.

## Exit-Code Contract (Zero Default-True Aggregation, Zero Auto-Fill)
- `0` (`PASS`): Every required check explicitly `status=="PASS"` AND `pass is True`.
- `1` (`FAIL`): Any check failure, missing/wrong subcommand, unrelated/missing checkpoint path, reversed/spoofed call stack, wrong-type/unhashable input, duplicate/missing/unknown CLI, tampered contract digest, wrong failure_code, missing field, wrong fingerprint, or digest mismatch.
- `2` (`PARTIAL`): Zero failures/blocks, >= 1 `NOT_RUN` (e.g., `pcbnew` unavailable on POSIX).
- `3` (`BLOCKED`): Missing runtime/fixture/contract or wrong OS for requested profile.

## Central Independent Replay Commands
- **WSL2 / POSIX + KiCad 9.0.9**:
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1r/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1r/offline_v327_verify_kit -p "test_offline_kit_contract.py" -v
  PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1r/qa_r1r_edge01_edge02_audit.py
  ```
- **Native Windows 11 NTFS**:
  ```powershell
  $env:PYTHONDONTWRITEBYTECODE="1"
  python engineering\qa\ic01_r1r\offline_v327_verify_kit\verify_v327_offline.py --profile windows_ntfs
  python -m unittest discover -s engineering\qa\ic01_r1r\offline_v327_verify_kit -p "test_offline_kit_contract.py" -v
  ```

## Explicit Boundaries (Unchanged)
- Real physical power-loss: `NOT_RUN`
- Windows production deployment: `BLOCKED`
- Stage 1: recommendation only (`self_activated_by_qa=false`); Stages 2–7 / INFRA / `formal_routing_authorized`: `BLOCKED` / `false`
