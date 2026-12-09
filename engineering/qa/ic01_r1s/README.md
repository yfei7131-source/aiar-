# ZYD HALO | IC01-R1-S-01 | 01 QA Deliverables (Contract v4.2)

- **Window**: `ZYD-HALO-01-QA` | **Branch**: `agent/qa-02` | **Parent HEAD**: `7115e0c3645c9db8655212e9e5c0e250a6530baa`
- **Central Commit**: `b519e93d2c0675047263241965c16aa751276254` (Task Plan Blob `72d2f665d34bb7a48b2d313562e1751ca7f3c10d`, R1-R Central Review Blob `84f5932c0094eab37752dc6f118cd118b490031c`)
- **Pinned 06 EDA v3.2.7**: `374018b7bfbea621a95bfebc5d33f70ca6fcb2b9` (10 modules & bundle `6cedf862...` untouched)
- **Pinned External Authoritative 7-CLI Contract**: Git Blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, SHA-256 `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`

## Central Four Counterexamples (`CE-01`..`CE-04`) Before-vs-After Summary
| ID | Defect | Mutation | Pinned R1-R v4.1 (`160c1fdd`) | R1-S Contract v4.2 | Status |
| --- | --- | --- | --- | --- | --- |
| `NORMAL` | Control | Valid 7-CLI + independent context | `PASS` | `PASS` | Verified |
| `CE-01` | `R1R-GPT-QA-01` | Duplicated legal call frame | `PASS` (repro `True`) | `FAIL` (`TRACE_DUPLICATE_CALL_FRAME` + `EXACT_CALL_CHAIN_MISMATCH`) | **CLOSED** |
| `CE-02` | `R1R-GPT-QA-01` | Inserted unrelated call frame | `PASS` (repro `True`) | `FAIL` (`TRACE_UNRELATED_OR_UNEXPECTED_FRAME` + `EXACT_CALL_CHAIN_MISMATCH`) | **CLOSED** |
| `CE-03` | `R1R-GPT-QA-02` | Missing `expected_fault_injection` (`None`) | `PASS` (repro `True`) | `FAIL` (`MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT`) | **CLOSED** |
| `CE-04` | `R1R-GPT-QA-02` | Missing ctx + all-7 `/tmp/forged` | `PASS` (repro `True`) | `FAIL` (`MISSING_INDEPENDENT_FAULT_INJECTION_CONTEXT`) | **CLOSED** |

## Native Regression Summary
- **WSL2 POSIX + KiCad 9.0.9**: `verify_v327_offline.py --profile posix_kicad9` → **`PASS (rc=0)`** (`verify_on_disk=True`, exact complete call chain on all 7 CLIs, 7/7 positive controls, wrong-permission live counterexample); `test_offline_kit_contract.py` → **`36/36 PASS`**; `EDGE-01` 5-timepoint invariants all `true`, `EDGE-02` runtime callers `0`.
- **Windows 11 NTFS**: `verify_v327_offline.py --profile windows_ntfs` → **`PASS (rc=0)`**; `test_offline_kit_contract.py` → **`36/36 PASS`**; `EDGE-01` isolated invariants all `true`.
- **Boundaries Preserved**: Stage 1 recommended ONLY (`self_activated_by_qa=false`), Stages 2–7 / INFRA / Windows prod `BLOCKED`, real physical power-loss `NOT_RUN`, raw `36/38` vs QA `38/38` & historical Central `28/30` / `18/20` preserved.
