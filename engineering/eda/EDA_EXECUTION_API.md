# ZYD HALO — EDA Execution API & Cross-Window Contract (`EDA_EXECUTION_API.md`)

- **API Version**: `3.2.0` (`IC01-R1-C-06` Targeted Security Closure of `V311-TRUST-01` & `V311-CLI-02`; supersedes `3.1.1`)
- **Owner**: Window `06_EDA` (branch `agent/eda-03`, sole writer of `engineering/eda/`)
- **Management & Peer Anchors**:
  - Central Management Anchor (`main`): `a31048136ead71a37c71d03144a5169e0b8bf92b` (`research/INT-02/CR01-R5-R6-R3/IC01-R1-B/`)
  - `01_QA` Independent Retest Anchor (`agent/qa-02`, PR `#11`): `4bd8abcdc814e5bc62783452b7a6b22d495df809` (`QA_ADMISSION.json`, `TRUST_BOUNDARY_RETEST.json`)
  - Prior `06_EDA` Input HEAD: `2f10094287a22597fafaa8f1b5ff03bcb714f80b` (`v3.1.1`)
  - `00_MASTER` Read-Only Reference: `ab28e60cec9fb773c69b2308f06a00530b010cae`
- **Governance & Production Deployment Status**:
  - **Code Remediation**: `V311-TRUST-01` & `V311-CLI-02` closed in candidate `v3.2.0` (`qa_admission_self_signed = false`)
  - **Production Trust Root Deployment**: **`BLOCKED`** (`PRODUCTION_TRUST_ROOT_UNDEPLOYED` — awaiting independent admin deployment of `/etc/zyd-halo/trust_root/master_trust_root.json`; production mode fails closed `rc=3`)
  - **Formal PCB Routing / Release**: `PROHIBITED / WAIT_01_QA_ADMISSION_AND_00_SNAP1 / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`

---

## 1. Exit Codes (`v3.2.0`)

| Status | Exit Code | Meaning |
| :--- | :---: | :--- |
| `PASS` | `0` | Pinned Ed25519 trust root verified, signed `--target-manifest`/`--auth-manifest`/`--trusted-baseline` verified, anti-replay passed, KiCad 9.0.9 DRC/ERC/parity & 8 gates passed, multi-file WAL atomic commit verified, nonce recorded. |
| `FAIL` | `1` | Unsigned/tampered/unknown/revoked Ed25519 signature, env/root substitution, replay detected, expiry/scope/object mismatch, DRC/ERC/parity/per-net/structural gate failure, disabled legacy entrypoint, or mid-commit rollback. Target & sentinel files **100% unchanged**. |
| `NOT_RUN` | `2` | `--dry-run` preflight succeeded (zero disk writes, zero nonce consumed) OR argparse rejected omitted mandatory flags / removed `--no-rollback` / `--no-drc`. |
| `BLOCKED` | `3` | Production trust root undeployed/writable (`PRODUCTION_TRUST_ROOT_UNDEPLOYED`), missing `.kicad_sch` (`MISSING_SCHEMATIC_PARITY_BLOCKED`), or missing `kicad-cli`. |
| *(CLI error)* | `10` | Missing `--out` when `--dry-run` is not set. |

---

## 2. Core `v3.2.0` Modules & Unified Entrypoints

1. **`engineering/eda/EDA-03/tools/halo_trust_core.py`**: Verify-only Ed25519 trust root loader (ZERO private keys/signing in runtime), domain-separated verification (`ZYD-HALO-V320-{TARGET-MANIFEST,AUTH-GRANT,TRUSTED-BASELINE}-V1`), `ReplayLedger` (`fcntl.flock`), `AtomicMultiFileTransaction` (WAL + `fsync` + crash recovery), and `StageTransactionContext`.
2. **`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py`** (`apply`, `export`, `verify`, `freeze-manifest`): Primary atomic patch engine; `freeze-manifest` outputs unsigned drafts only (`UNSIGNED_DRAFT_REQUIRES_00_MASTER_ED25519_SIGNATURE`).
3. **`engineering/eda/EDA-03/tools/halo_unified_mutations.py`** + **`engineering/eda/tools/halo_eda_exec.py`**: Unifies `place` (`--no-rollback` removed), `edit-sch`, `route-region`, and `apply-patch` under the exact same 7-stage `v3.2.0` trust + native KiCad 9.0.9 + multi-file atomic commit pipeline.
4. **Legacy Lockdowns (`V311-CLI-02`)**: `apply_halo_v2_patch.py` & `patch_engine.py` delegated 100% to `v3.2.0`; `halo_v3_sipi_router.py` upgraded to `v3.2.0`; `router_6l_hdi.execute_region_routing()` requires verified `StageTransactionContext`; `halo_v2_hybrid_router.py`, `run_eda01_benchmarks.py`, and `run_phase_ab_isolated_experiments.py` hard-disabled (`rc=1`); `eda02_harness.py` converted to strictly isolated read-only audit.

---

## 3. Native Verification Commands (`KiCad 9.0.9`)

```bash
# Historical 22-case native KiCad 9.0.9 regression (migrated to isolated Ed25519 fixtures)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# New 19-case v3.2.0 adversarial security, unified entrypoint & multi-file atomic transaction suite
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v320_security_and_entrypoints.py

# Full one-click reproduction, git scope isolation guard & SHA256SUMS verification
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```

Detailed architecture & deployment specs: [`EDA-03/TRUST_MODEL_AND_BOUNDARY.md`](EDA-03/TRUST_MODEL_AND_BOUNDARY.md), [`EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md`](EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md), [`EDA-03/TRUST_ROOT_DEPLOYMENT_GUIDE.md`](EDA-03/TRUST_ROOT_DEPLOYMENT_GUIDE.md), [`EDA-03/QA_INDEPENDENT_ADMISSION_GUIDE.md`](EDA-03/QA_INDEPENDENT_ADMISSION_GUIDE.md).
