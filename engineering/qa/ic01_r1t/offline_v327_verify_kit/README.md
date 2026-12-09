# HALO EDA Executor v3.2.7 (`374018b7`) — Self-Contained Offline Minimal Verification Kit (Contract v5.0)

Closes Central defects `R1S-GPT-QA-01` (`CE-T1`/`CE-T2`), `R1S-GPT-QA-02` (`CE-T3`), and retains ALL 9 prior CEs (`R1R/R1Q/R1P/R1O/R1N`).
**Zero modifications** to the 10 governed v3.2.7 runtime modules, bundle `6cedf862be5d0080077dcbe9c93b5243acf61c0770fbbae302324672bcb4ab2c`, or external authoritative `FROZEN_7CLI_CONTRACT.json` (Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, SHA-256 `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`).

## Contract v5.0 Trust, Anti-Replay & Semantic Verification
1. **Cryptographic Trusted Provenance (`CE-T1`)**: Ephemeral isolated `TrustedHarnessAuthority` issues Ed25519-signed fault-injection contexts carrying a 128-bit random `run_nonce` and exact allowlisted `injection_source="ISOLATED_QA_HARNESS_SIGNED_CONTEXT"`. Missing `trusted_verifier` returns **`BLOCKED`** (zero self-attestation).
2. **Atomic Anti-Replay & Mode Separation (`CE-T2`)**:
   - `FRESH_RUN_ATTESTATION` (default): requires isolated OS-locked, hash-chained `IsolatedRunReplayStore` (POSIX `fcntl.flock` / Windows atomic `O_CREAT|O_EXCL` lockfile), atomically consuming `(run_tx_id, run_nonce, barrier_commit_id, context_sha256)` — exact replay or concurrent race is rejected (`FRESH_RUN_EVIDENCE_REPLAY_REJECTED`), corrupted/broken/missing store fails closed.
   - `HISTORICAL_ARCHIVE_READONLY`: permits lawful repeated offline reading of archived signed evidence while strictly stamping `fresh_execution_attested=False` and `pass=False` (structurally blocked from claiming fresh-run `PASS`).
3. **Real `halo_trust_core` On-Disk Semantic Verification (`CE-T3`)**: `verify_on_disk=True` validates `halo_replay_ledger_v4` hash-chain/schema/durability proof, `halo_replay_checkpoint_v1` JSONL hash-chain and exact cross-binding (`ledger_id`, `ledger_file_sha256`, `ledger_chain_tip_sha256`, `ledger_sequence_number`), `halo_durability_proof_v1` barrier schema/bytes/hash/commit_id, AND live `load_and_verify_external_checkpoint()` failing closed with `rc=3 REPLAY_CHECKPOINT_DURABILITY_UNPROVEN_BLOCKED`.

## Exit-Code Contract
`PASS=0` / `FAIL=1` / `PARTIAL=2` / `BLOCKED=3`.
Stage 1 NOT self-activated; Stages 2–7 / INFRA / Windows prod `BLOCKED`; physical power-loss `NOT_RUN`.
