# ZYD HALO EDA v3.2.7 Self-Contained Offline Verification Kit (Contract v5.1)

- **Contract Version**: `5.1` (closes `R1T-GPT-QA-01` & `R1T-GPT-QA-02`, linked to `R1S-GPT-QA-01/02`, retaining all 12 prior Central CEs).
- **Pinned 06 Runtime (`374018b7`, SIGNOFF blob `1a3aed3c`)**: 10 runtime modules and bundle (`6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`) strictly read-only and untouched.
- **Authoritative Frozen 7-CLI Contract**: `FROZEN_7CLI_CONTRACT.json` (`aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`, Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`), untouched.
- **Exit Codes**: `PASS=0`, `FAIL=1`, `PARTIAL=2`, `BLOCKED=3`.

## Key Contract v5.1 Guarantees
1. **Authority-Owned Unique Anti-Replay Store & Continuity Lifecycle (`TrustedHarnessAuthority`)**:
   - Explicit authorized isolated initialization (`initialize_isolated`) creates an ephemeral Ed25519 keypair, unique `authority_id`, `store_genesis_id`, single canonical store path (`canonical_store_path_sha256`), and companion signed Continuity Anchor.
   - Caller path switching (`replay_guard_store_path` override) is structurally rejected (`CALLER_REPLAY_STORE_OVERRIDE_FORBIDDEN`).
   - Fresh-run attestation ALWAYS enforces `require_existing=True` (zero auto-reinit after deletion), full Ed25519 signature verification on every store entry, companion anchor parity, and in-process/restart monotonic continuity.
   - **Honest Threat-Model Boundary**: Local files/hash chains do NOT defend against a privileged host/OS root adversary simultaneously rolling back store + anchor + memory; host-independent anti-rollback requires external INFRA root-of-trust (`BLOCKED`).
2. **Mandatory On-Disk Semantic Verification for All Fresh-Run Attestations**:
   - `verify_on_disk` defaults to `True` and passing `verify_on_disk=False` in `FRESH_RUN_ATTESTATION` is structurally rejected (`FRESH_RUN_MANDATORY_ON_DISK_SEMANTIC_VERIFICATION_CANNOT_BE_DISABLED`).
   - Full `halo_trust_core` semantic validation (`semantic_verified=True`) MUST pass BEFORE atomic replay-store consumption.
   - `HISTORICAL_ARCHIVE_READONLY` allows repeated offline reads without mutating replay state, always returning `pass=False` and `fresh_execution_attested=False`.

## Commands
```bash
# POSIX / WSL2 + KiCad 9.0.9 full run
PYTHONDONTWRITEBYTECODE=1 python3 verify_v327_offline.py --profile posix_kicad9

# Windows 11 NTFS isolated run
python verify_v327_offline.py --profile windows_ntfs

# Full 54-test Contract v5.1 regression suite
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s . -p 'test_offline_kit_contract.py' -v
```
