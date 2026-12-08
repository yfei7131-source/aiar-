# ZYD HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit

Zero network access and zero external repository paths required.

## Contents

- `runtime/engineering/eda/...`: Verbatim pure-LF copies of all 10 governed v3.2.7 runtime modules (matching bundle SHA-256 `6cedf86299476b0fc2d227496f1d458a3071d8a8b146b75666e1160d7e320b9f`) plus the 2 helper modules (`mechanical_guard.py`, `qa_bridge.py`) imported by `halo_eda_exec.py`.
- `fixtures/test_crypto_fixtures.py`: Isolated test CA fixture (used only in `--isolated-test-mode`, zero private-key primitives in runtime modules).
- `fixtures/minimal_r2_hw/`: Minimal isolated `PCB2_Left_Sub_30mm_r6r2` KiCad project + footprint/symbol tables (no nested `.zip`).
- `EXPECTED_DIGESTS_AND_DEPS.json`: Expected SHA-256 digests for all 10 runtime modules, bundle digest, and WSL2 KiCad 9.0.9 dependency fingerprint (`d1cd846e55be30615c680f4cb5006852513151176c9b831a7b4679cd0573a586`).
- `verify_v327_offline.py`: Standalone verifier automatically adapting to POSIX (WSL2 + KiCad 9.0.9) vs Native Windows 11 NTFS.

## Verified Commands & Exit Codes

### 1. POSIX / WSL2 + KiCad 9.0.9 (Primary Target Platform)
```bash
python3 engineering/qa/ic01_r1n/offline_v327_verify_kit/verify_v327_offline.py
```
- Expected exit code: `0` (`all_checks_passed: true`)
- Verified checks:
  - `10/10` governed runtime module SHA-256 match + `bundle_sha256` match (`6cedf862...`)
  - Dependency fingerprint match (`d1cd846e...`, Python 3.12.3, cryptography 41.0.7, pcbnew 9.0.9)
  - `os.ftruncate` calls = `0`; private-key primitives in runtime modules = `{}`
  - `PROOF_01`: Step-5 barrier fail-closed (`rc=3`) + recovery (`rc=0`) + post-recovery load (`rc=0`)
  - `PROOF_02`: Stacked replace + cleanup EIO fail-closed (`rc=3`, `PRE_REPLACE_REPLACE_AND_PROOF_RESTORE_FAILED`) + recovery (`rc=0`)
  - `PROOF_03`: Mutual pending checkpoint block (`rc=3`) + `SYNC_PENDING` recovery
  - `ALL_7_KICAD9_CLIS_BARRIER_BLOCK`: All 7 real KiCad 9.0.9 CLIs (`v3 apply`, `v2 apply`, `patch_engine apply`, `halo_eda_exec place/edit-sch/route-region`, `halo_v3_sipi_router`) reject untrusted barrier state with `rc=3` (`REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED`) and 0-byte target/output write.

### 2. Native Windows 11 NTFS (Isolated NTFS Proof + Production Block Verification)
```powershell
python engineering\qa\ic01_r1n\offline_v327_verify_kit\verify_v327_offline.py
```
- Expected exit code: `0` (`all_checks_passed: true`)
- Verified checks:
  - `10/10` governed runtime module SHA-256 match + `bundle_sha256` match (`6cedf862...`)
  - `PROOF_04`: Isolated NTFS Stage-4 fsync EIO (`rc=3`, `PENDING_REPLACE_AND_DIR_FSYNC`) + pre-recovery load block (`rc=3`) + `FlushFileBuffers` recovery (`rc=0`)
  - Production mode on Windows unconditionally blocked (`rc=3`, `REPLAY_LEDGER_UNSUPPORTED_PLATFORM_LOCK_BLOCKED`).

## Explicit Platform & Gate Boundaries
- Real physical power-loss / hardware crash testing: `NOT_RUN`
- Windows production execution: `BLOCKED`
- Stages 2–7 / formal routing / formal hardware mutation: `BLOCKED` (`formal_routing_authorized=false`)
