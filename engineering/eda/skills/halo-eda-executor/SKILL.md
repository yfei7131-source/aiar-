---
name: halo-eda-executor
description: "ZYD HALO 6-layer JLC06081H KiCad 9.0.9 headless EDA execution skill (candidate v3.2.3, NOT production-admitted). Provides verify-only Ed25519 trust-root verification, signed target_class & canonical path hash bindings (GAP-V322-M04-01), TEST-CAP vs SNAP1-FORMAL namespace isolation & continuous anti-replay ledger (GAP-V322-M04-02), independent 01_QA platform capability & formal target clearance credentials without circular dependency (GAP-V322-M04-03), strict template-validator parity (OBS-04), write-ahead multi-file atomic transactions, and KiCad 9.0.9 8-gate zero-regression verification."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.2.3"
  release_status: "CANDIDATE_NOT_RELEASED"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli + cryptography Ed25519)"
---

# HALO EDA Executor Skill (Candidate `v3.2.3`)

Deterministic, cryptographically anchored, SI/PI-disciplined 6-layer KiCad `9.0.9` candidate execution layer for ZYD HALO (`IC01-R1-G-06`).

## Non-Negotiable `v3.2.3` Security & Governance Invariants

1. **Verify-Only Ed25519 Trust Root (`V311-TRUST-01`)**:
   - Runtime executor contains ZERO private keys or signing functions (`Ed25519PublicKey` verify-only).
   - Default `PRODUCTION` mode pins root-owned `0444` `/etc/zyd-halo/trust_root/master_trust_root.json`; fails closed (`rc=3`, `PRODUCTION_TRUST_ROOT_UNDEPLOYED`) when undeployed.
2. **Signed `target_class` & Canonical Path Hash Binding (`GAP-V322-M04-01`)**:
   - Mandatory signed `target_class` (`CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` vs `FORMAL_SNAP1`) across `halo_target_manifest_v2` (`2.0.0`), `halo_master_authorization_v2` (`2.1.0`), and `halo_master_trusted_baseline_v2` (`2.1.0`). Legacy schemas fail closed (`rc=1`).
   - Enforces canonical realpath SHA-256 bindings on target & output paths and strict mutual exclusion between non-formal test domains and formal release domains (never relying on filenames or prefixes).
3. **Namespace Isolation & Continuous Anti-Replay (`GAP-V322-M04-02`)**:
   - Cryptographically binds `TEST-CAP` (`^(?:MASTER-)?TEST-CAP-*`) <-> `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` and `SNAP1-FORMAL` (`^(?:MASTER-)?SNAP1-FORMAL-*`) <-> `FORMAL_SNAP1`; generic `MASTER-*` prefixes are rejected.
   - Continuous `ReplayLedger` (`halo_replay_ledger_v3`) is never wiped and rejects global `nonce`, `approval_id`, or `auth_manifest_sha256` reuse across all classes.
4. **Independent Split QA Credentials Without Circular Dependency (`GAP-V322-M04-03`)**:
   - `CONTROLLED_TEST_SNAPSHOT_NON_FORMAL` executes without requiring Stage 4/6 QA credentials (breaking Stage 3/4 circular deadlock).
   - `FORMAL_SNAP1` mandatorily requires BOTH `01_QA`-signed `--platform-admission` (`QA_PLATFORM_CAPABILITY_ADMISSION.json`, `formal_routing_authorized=false`) AND `--formal-target-clearance` (`QA_FORMAL_TARGET_CLEARANCE.json`, bound to exact engine version & live formal target hashes). Production `01_QA` trust-chain extension remains `BLOCKED` (`rc=3`) pending Central/Owner approval.
5. **Governance Red Lines**:
   - `qa_admission_self_signed = false`; candidate `v3.2.3` completion does NOT constitute production admission or formal PCB routing authorization.
