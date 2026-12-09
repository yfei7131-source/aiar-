# ZYD HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v3.0)

Closes **`R1O-GPT-QA-01`** and inherits **`R1N-GPT-QA-01` Contract v2.0** strictly within `engineering/qa/ic01_r1p/offline_v327_verify_kit/` without modifying any of the 10 governed v3.2.7 runtime modules, their SHA-256 digests, or bundle digest (`6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`).

## Pre-Frozen 7-CLI Contract (`FROZEN_7CLI_CONTRACT.json`)
- File SHA-256: `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`
- Freezes BEFORE execution for all 7 real KiCad 9.0.9 CLIs:
  - Negative barrier rejection: `expected_negative_exit_code = 3`, structured JSON parse required, `expected_negative_failure_code = "REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED"`, zero output files, and unchanged target/ledger/checkpoint SHA-256s. Passing solely on `rc == 3` is **forbidden**.
  - Wrong-permission distinction: live `v3 apply` with `place_footprint`-only auth returns `rc = 1` / `AUTH_OPERATION_OUT_OF_SCOPE` (distinct from barrier `failure_code` and rejected by the binding evaluator).
  - Fault-free legitimate positive controls: all 7 CLIs execute their authorized operation (`rc = 0`), create non-empty verified KiCad outputs, mutate `replay_ledger.json`, and preserve input source files byte-for-byte.

## Strict Status & Exit-Code Contract (ZERO default-True aggregation)
| Overall Status | Exit Code | `all_checks_passed` | Meaning |
|---|---|---|---|
| `PASS` | `0` | `true` | Every required check explicitly `status=="PASS"` AND `pass is True`, 10/10 module SHA-256 + bundle match, exact WSL2 KiCad 9.0.9 fingerprint (on `posix_kicad9`), 7/7 CLI `failure_code` binding + wrong-permission distinction + 7/7 CLI positive controls PASS. |
| `FAIL` | `1` | `false` | Any failure, wrong `failure_code`, missing field, wrong fingerprint, or digest mismatch. |
| `PARTIAL` | `2` | `false` | Zero failures/blocks, >= 1 required check `NOT_RUN` (e.g., `pcbnew` missing on POSIX). |
| `BLOCKED` | `3` | `false` | Missing runtime/fixture/contract or incompatible OS/profile. |

## Verified Commands & Exit Codes
1. **POSIX / WSL2 + KiCad 9.0.9 (Full Negative Binding + Wrong-Auth + 7-CLI Positive Controls)**:
   ```bash
   python3 engineering/qa/ic01_r1p/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
   ```
   - Native WSL2 KiCad 9.0.9 result: `PASS` (`rc=0`, `all_checks_passed=true`, `305.97s`).
2. **Native Windows 11 NTFS**:
   ```powershell
   python engineering\qa\ic01_r1p\offline_v327_verify_kit\verify_v327_offline.py --profile windows_ntfs
   ```
   - Native Windows 11 NTFS result: `PASS` (`rc=0`, `all_checks_passed=true`, `PROOF-04` + Windows prod block `rc=3`).
3. **Contract v3.0 Regression Suite (12 tests covering all counterexamples)**:
   ```bash
   python3 -m unittest discover -s engineering/qa/ic01_r1p/offline_v327_verify_kit -p test_offline_kit_contract.py -v
   ```

## Explicit Boundaries
- Real physical power-loss testing: `NOT_RUN`
- Windows production execution: `BLOCKED`
- Stages 2–7 / formal routing / formal hardware mutation: `BLOCKED` (`formal_routing_authorized=false`)
