---
name: halo-eda-executor
description: "ZYD HALO 6-layer JLC06081H KiCad 9.0.9 headless EDA execution skill (v3.2.0). Provides verify-only Ed25519 cryptographic trust-root verification with strict production/isolated-test separation (V311-TRUST-01), anti-replay nonce ledger, unified lockdown of all PCB/schematic mutation entrypoints (V311-CLI-02), write-ahead journaled multi-file atomic transactions, and KiCad 9.0.9 8-gate zero-regression verification."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.2.0"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli + cryptography Ed25519)"
---

# HALO EDA Executor Skill (`v3.2.0`)

Deterministic, cryptographically anchored, SI/PI-disciplined 6-layer KiCad `9.0.9` execution layer for ZYD HALO.

## Non-Negotiable `v3.2.0` Security & Governance Invariants

1. **Verify-Only Ed25519 Trust Root (`V311-TRUST-01`)**:
   - Runtime executor contains ZERO private keys or signing functions (`Ed25519PublicKey` verify-only).
   - Default `PRODUCTION` mode pins root-owned `0444` `/etc/zyd-halo/trust_root/master_trust_root.json`; cannot be overridden via CLI, env vars, repo configs, or patches; fails closed (`rc=3`, `PRODUCTION_TRUST_ROOT_UNDEPLOYED`) when undeployed.
   - All formal mutations require domain-separated Ed25519 signatures on `--target-manifest`, `--auth-manifest` (`halo_master_authorization_v2`), AND `--trusted-baseline` (`halo_master_trusted_baseline_v2`) plus unique anti-replay `nonce` tracking (`ReplayLedger`). Zero fallback to unsigned v3.1.1 JSON.
   - `--isolated-test-mode` requires explicit `--isolated-test-trust-root` with `TEST-ISOLATED-*` keys ONLY, refuses formal repository paths, and stamps `production_trust_root_verified = false`.
2. **Unified Mutation Entrypoint Lockdown (`V311-CLI-02`)**:
   - `--no-rollback` and `--no-drc` permanently removed.
   - `apply`, `apply-patch`, `place`, `edit-sch`, `route-region`, and `halo_v3_sipi_router` ALL execute the unified 7-stage pipeline with KiCad `9.0.9` native DRC/ERC/parity and multi-file WAL atomic commit (`AtomicMultiFileTransaction`).
   - Legacy routers/benchmarks (`halo_v2_hybrid_router.py`, `run_eda01_benchmarks.py`, `run_phase_ab_isolated_experiments.py`) are hard-disabled; direct `router_6l_hdi.execute_region_routing()` requires verified `StageTransactionContext`; `eda02_harness.py` is strictly isolated read-only.
3. **Governance Red Lines**:
   - `qa_admission_self_signed = false`; NEVER claim production admission from isolated test runs.
   - NEVER execute formal PCB routing before `01_QA` admission `PASS`, independent production trust root deployment, and `00_MASTER` `SNAP-1` release.
