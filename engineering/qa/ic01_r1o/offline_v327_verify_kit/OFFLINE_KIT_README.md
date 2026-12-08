# ZYD HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v2.0)

Fixes `R1N-GPT-QA-01` strictly within `engineering/qa/ic01_r1o/offline_v327_verify_kit/` without modifying any of the 10 governed v3.2.7 runtime modules, their SHA-256 digests, or bundle digest (`6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`).

## Strict Status & Exit-Code Contract (ZERO default-True aggregation)

| Overall Status | Exit Code | `all_checks_passed` | Meaning |
|---|---|---|---|
| `PASS` | `0` | `true` | Every required check for the active profile explicitly present with `status=="PASS"` AND `pass is True`, 10/10 module SHA-256 + bundle match, `os.ftruncate==0`, 0 private-key primitives, and exact WSL2 KiCad 9.0.9 dependency fingerprint match (on `posix_kicad9`). |
| `FAIL` | `1` | `false` | Any check failed, missing required check, missing boolean `pass` or `status` field, module/bundle digest mismatch, or dependency fingerprint mismatch. |
| `PARTIAL` | `2` | `false` | Zero failures/blocks, but >= 1 required check is `NOT_RUN` (e.g., `pcbnew` missing on POSIX). |
| `BLOCKED` | `3` | `false` | Missing runtime module/fixture or incompatible OS/profile prerequisite. |

## Verified Commands & Exit Codes

1. **POSIX / WSL2 + KiCad 9.0.9 (Primary Target Platform)**:
   ```bash
   python3 engineering/qa/ic01_r1o/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9
   ```
   - Native WSL2 KiCad 9.0.9 result: `PASS` (`rc=0`, `all_checks_passed=true`, all 7 real KiCad 9.0.9 CLIs `rc=3`, 0-byte write).
   - Missing `pcbnew` container result: `PARTIAL` (`rc=2`, `all_checks_passed=false`).
2. **Native Windows 11 NTFS**:
   ```powershell
   python engineering\qa\ic01_r1o\offline_v327_verify_kit\verify_v327_offline.py --profile windows_ntfs
   ```
   - Native Windows 11 NTFS result: `PASS` (`rc=0`, `all_checks_passed=true`, `PROOF-04` + Windows prod block `rc=3`).
3. **Contract Regression Suite (5 counterexamples + genuine PASS)**:
   ```bash
   python3 -m unittest discover -s engineering/qa/ic01_r1o/offline_v327_verify_kit -p test_offline_kit_contract.py -v
   ```
   - Verified `7/7 OK` (`rc=0`) on both WSL2 KiCad 9.0.9 and Native Windows 11 NTFS.

## Explicit Boundaries
- Real physical power-loss testing: `NOT_RUN`
- Windows production execution: `BLOCKED`
- Stages 2–7 / formal routing / formal hardware mutation: `BLOCKED` (`formal_routing_authorized=false`)
