---
name: halo-eda-executor
description: "ZYD HALO 6-layer JLC06081H KiCad 9.0.9 headless EDA execution skill (candidate v3.2.5, NOT production-admitted). Provides verify-only Ed25519 dual trust-root separation (DEC-09 independent /etc/zyd-halo/trust_root/qa_trust_root.json vs master_trust_root.json), fail-closed hash-chained ReplayLedger v4 with strictly continuous & idempotent dual-locked external checkpoint sealing and WAL crash recovery (R1G-EDA-LEDGER-01 / R1H-EDA-CHECKPOINT-01), signed target_class & canonical path bindings, TEST-CAP vs SNAP1-FORMAL namespace isolation, live executor code/dependency/evidence digest binding on QA credentials without circular dependency, and KiCad 9.0.9 8-gate atomic commit."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.2.5"
  release_status: "CANDIDATE_NOT_RELEASED"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli + cryptography Ed25519)"
---

# HALO EDA Executor Skill (Candidate `v3.2.5`)

Deterministic, cryptographically anchored, SI/PI-disciplined 6-layer KiCad `9.0.9` candidate execution layer for ZYD HALO (`IC01-R1-I-06`; remediates `R1H-EDA-CHECKPOINT-01` on top of `v3.2.4`).

## Non-Negotiable `v3.2.5` Security & Governance Invariants

1. **Dual Verify-Only Ed25519 Trust Roots (`V311-TRUST-01` + `DEC-09`)**:
   - Runtime executor contains ZERO private keys or signing functions (`Ed25519PublicKey` verify-only).
   - Default `PRODUCTION` mode pins root-owned `0444` `/etc/zyd-halo/trust_root/master_trust_root.json` (`00_MASTER`/`CENTRAL_SECURITY_ADMIN` ONLY) AND independent `/etc/zyd-halo/trust_root/qa_trust_root.json` (`01_QA` ONLY).
   - Cross-role signing and reusing the same 32-byte Ed25519 public key entity across both roots are strictly rejected (`DUAL_TRUST_ROOT_PUBLIC_KEY_REUSE_FORBIDDEN`). Undeployed roots fail closed (`rc=3`).
2. **Fail-Closed Anti-Replay Ledger & Continuous External Checkpoint (`R1G-EDA-LEDGER-01` + `R1H-EDA-CHECKPOINT-01`)**:
   - `halo_replay_ledger_v4` strictly validates schema, record fields/types, hash-chain continuity, and global uniqueness across all classes/namespaces; corrupted JSON, empty files, unknown schemas, invalid records, I/O errors, unexpected missing ledgers, and rollback/truncation against independent `/var/log/zyd-halo-audit/ledger_checkpoint.jsonl` ALL fail closed (never treated as empty or unconsumed; original anomalous bytes preserved untouched).
   - External checkpoint sealing (`append_external_checkpoint_record`) enforces deadlock-free dual locking (`ledger.lock` -> `checkpoint.lock`), single-read snapshots (zero TOCTOU), exact same-sequence idempotency (rejecting conflicting same-sequence chains with `REPLAY_CHECKPOINT_SAME_SEQ_HISTORY_CONFLICT`), cryptographic historical prefix continuity across all prior checkpoints (`REPLAY_CHECKPOINT_HISTORY_DISCONTINUITY_DETECTED`), and atomic pinned-dir `os.fsync(fd)` + `os.replace` + `os.fsync(dir_fd)` durability (fail-closed `REPLAY_CHECKPOINT_PERSISTENCE_FAILED`).
   - Production first bootstrap and legacy `v1`/`v2`/`v3` migration require signed independent authorization (`bootstrap_replay_ledger_authorized` / `migrate_replay_ledger_authorized`). Windows lacks equivalent POSIX lock/durability semantics and is blocked in production (`rc=3`).
   - Two-phase WAL commit reservation (`reserve_for_commit` -> `tx.commit` -> `finalize_consumed`) blocks concurrent double-writes and recovers pre/post-commit crash states conservatively.
3. **Signed `target_class`, Namespace Isolation & Live Digest-Bound Split QA Credentials**:
   - Retains all `v3.2.3` `target_class`, canonical realpath/FS-case-aware path bindings, and `TEST-CAP` vs `SNAP1-FORMAL` namespace isolation.
   - `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` executes without requiring `qa_trust_root.json` or Stage 4 credentials (zero circular dependency).
   - `FORMAL_SNAP1` requires independent `00_MASTER` formal authorization + `01_QA`-signed Stage 4 `--platform-admission` (`formal_routing_authorized=false`, bound to live `executor_code_bundle_sha256`, `dependency_fingerprint_sha256`, both trust roots, and controlled test evidence) + `01_QA`-signed Stage 6 `--formal-target-clearance` (bound to Stage 4 SHA-256, live digests, and formal target hashes).
4. **Governance Red Lines**:
   - `qa_admission_self_signed = false`; `DEC-09` design approval does NOT authorize production key generation/deployment; Stage 1 new-version admission requires independent `01_QA` review; Stage 2–7 remain `BLOCKED` (`formal_routing_authorized = false`).
