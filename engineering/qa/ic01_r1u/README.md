# IC01-R1-U-01 — Independent QA Verification Package (Contract v5.1)

- **Window**: `ZYD-HALO-01-QA` (`agent/qa-02`, parent `eab549f7714fdb48b4d8506eb9b90271b37acc8a`)
- **Authorized Scope**: DEC-99/101/102 minimal remediation of `R1T-GPT-QA-01` (authority-owned unique anti-replay store & continuity lifecycle) and `R1T-GPT-QA-02` (mandatory on-disk semantic verification for all fresh-run attestations) strictly inside isolated `engineering/qa/ic01_r1u/`.
- **Pinned 06 EDA v3.2.7**: `374018b7bfbea621a95bfebc5d33f70ca6fcb2b9` (10 runtime modules & bundle `6cedf862...` untouched; SIGNOFF blob `1a3aed3c74c74a0af0d2c6c454a4946035298ca1`).
- **Authoritative Frozen 7-CLI Contract**: `FROZEN_7CLI_CONTRACT.json` (`aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`, Git blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, untouched).

## Deliverables
- `FIXED_INPUT_INDEX.json` — Live verification of all 15 pinned commits/blobs, SHA-256 digests, and native toolchains.
- `U0_BEFORE_AFTER_COUNTEREXAMPLES.json` — Live before-vs-after reproduction of `CE-U1`, `CE-U2`, `CE-U3` + controls + all 12 retained historical CEs.
- `U1_AUTHORITY_AND_FRESH_SEMANTICS.json` — Contract v5.1 specification, continuity lifecycle, honest threat-model boundary, and mandatory fresh semantics.
- `U2_NATIVE_REGRESSION_EVIDENCE.json` — Strictly separated WSL2 KiCad 9.0.9 (54/54 PASS) vs Windows 11 NTFS (54/54 PASS) evidence, 7-CLI negative/positive/wrong-permission, PROOF-01..04, EDGE-01/02, and offline kit inventory.
- `GATE_AND_DEFECT_MATRIX.json` — Scoped closure of `R1T-GPT-QA-01`/`02` (linked to `R1S-GPT-QA-01`/`02`) and preservation of all 38 formal gates & blockers.
- `SIGNOFF.json` — Final QA signoff contract and Stage 1 recommendation (NOT self-activated).
- `R1U_NATIVE_EXECUTION_LOG.txt` — Native commands, exit codes, and outputs.
- `offline_v327_verify_kit/` — Self-contained offline verification kit (Contract v5.1).

## Central Independent Replay Commands
```bash
# 1. Live U0 Before-vs-After CE-U1..U3 comparison
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1u/qa_r1u_u0_before_after.py

# 2. Native WSL2/POSIX + KiCad 9.0.9 full verifier (exit codes: PASS=0 FAIL=1 PARTIAL=2 BLOCKED=3)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1u/offline_v327_verify_kit/verify_v327_offline.py --profile posix_kicad9

# 3. Contract v5.1 54-test regression suite
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1u/offline_v327_verify_kit -p 'test_offline_kit_contract.py' -v

# 4. EDGE-01 (5-timepoint) & EDGE-02 AST audit
PYTHONDONTWRITEBYTECODE=1 python3 engineering/qa/ic01_r1u/qa_r1u_edge01_edge02_audit.py

# 5. Deliverables integrity & governance check
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s engineering/qa/ic01_r1u -p 'test_ic01_r1u_deliverables.py' -v
```
