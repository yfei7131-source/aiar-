# IC01-R1-T-01 — Independent QA Verification Package (Contract v5.0)

- **Window**: `ZYD-HALO-01-QA` (`agent/qa-02`, parent `436d6822a3a571aeaa5f99ed91bae4cd85f9601b`)
- **Authorized Scope**: DEC-90 remediation of `R1S-GPT-QA-01` (trusted injection origin & anti-replay) and `R1S-GPT-QA-02` (real `halo_trust_core` semantic on-disk verification) strictly inside isolated `engineering/qa/ic01_r1t/`.
- **Pinned 06 EDA v3.2.7**: `374018b7bfbea621a95bfebc5d33f70ca6fcb2b9` (10 runtime modules & bundle `6cedf862...` untouched; SIGNOFF blob `1a3aed3c74c74a0af0d2c6c454a4946035298ca1`).
- **Authoritative Frozen 7-CLI Contract**: `FROZEN_7CLI_CONTRACT.json` (`aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`, Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, untouched).

## Deliverables
- `FIXED_INPUT_INDEX.json` — Live verification of all 12 pinned commits/blobs, SHA-256 digests, and native toolchains.
- `T0_BEFORE_AFTER_COUNTEREXAMPLES.json` — Live before-vs-after reproduction of `CE-T1`, `CE-T2`, `CE-T3` + normal control + retained old 5 R1-R & 4 R1-S CEs.
- `T1_TRUST_AND_REPLAY_CONTRACT.json` — Contract v5.0 specification (`TrustedHarnessAuthority`, `IsolatedRunReplayStore`, `FRESH_RUN_ATTESTATION` vs `HISTORICAL_ARCHIVE_READONLY`, `halo_trust_core` semantic validation).
- `T2_NATIVE_REGRESSION_EVIDENCE.json` — Strictly separated native WSL2 KiCad 9.0.9 (45/45 PASS) vs Windows 11 NTFS (45/45 PASS) evidence, 7-CLI negative/positive/wrong-permission, PROOF-01..04, EDGE-01/02, and offline kit inventory.
- `GATE_AND_DEFECT_MATRIX.json` — Closure of `R1S-GPT-QA-01`/`02` and preservation of all 38 formal gates & blockers.
- `SIGNOFF.json` — Final QA signoff contract and Stage 1 recommendation (NOT self-activated).
- `R1T_NATIVE_EXECUTION_LOG.txt` — Native commands, exit codes, and outputs.
- `offline_v327_verify_kit/` — Self-contained offline verification kit (Contract v5.0).

## Central Independent Replay Commands
```bash
# 1. Live T0 Before-vs-After CE-T1..T3 comparison
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1t/qa_r1t_t0_before_after.py

# 2. Native WSL2/POSIX + KiCad 9.0.9 full verifier (exit codes: PASS=0 FAIL=1 PARTIAL=2 BLOCKED=3)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1t/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9

# 3. Contract v5.0 45-test regression suite
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1t/offline_v327_verify_kit -p 'test_offline_kit_contract.py' -v

# 4. EDGE-01 (5-timepoint) & EDGE-02 AST audit
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1t/qa_r1t_edge01_edge02_audit.py

# 5. Deliverables integrity & governance check
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1t -p 'test_ic01_r1t_deliverables.py' -v
```

## Preserved Governance Boundaries
- Stage 1 is **NOT** self-activated by QA; Stages 2–7, INFRA deployment, and Windows production remain **BLOCKED**.
- Real physical power-loss remains **NOT_RUN**; `formal_routing_authorized=false`; `SNAP-1 BLOCKED`; `NOT FROZEN / NOT FOR FAB`.
- Original 06 raw `36/38` and QA semantic `38/38` remain strictly separated; historical Central partial replay records (`34/36`, `28/30`, `18/20`) preserved unmodified.
