# ZYD HALO | IC01-R1-R-01 | 01 QA Deliverables (Contract v4.1)

- **Window**: `ZYD-HALO-01-QA` | **Branch**: `agent/qa-02` | **Parent HEAD**: `1dd66e51b106bc7f3d5cd12ebae0795f6a38471d`
- **Central Commit**: `c0c1923bcfc02fe28463305780243b0fe7e6810a` (Task Plan Blob `710988683568bca4639bbdf9134e1503ef18dece`, R1-Q Central Review Blob `ecda1e01c5aef417c3a422025e6ba61550d6b77c`)
- **Pinned 06 EDA v3.2.7**: `374018b7bfbea621a95bfebc5d33f70ca6fcb2b9` (SIGNOFF Blob `1a3aed3c74c74a0af0d2c6c454a4946035298ca1`, 10 modules & bundle `6cedf862...` untouched)
- **Pinned External Authoritative 7-CLI Contract**: Git Blob `0b8a98580c17cb885f47c154d0d6bb1fbe1807cd`, SHA-256 `aa8eb9698366eb622805000fa7cc54caf047ea7531fa4a6ad7231f5fd355782c`

## Central Five Counterexamples (`CE-01`..`CE-05`) Before-vs-After Summary
| ID | Defect | Mutation | Pinned R1-Q (`873d0f5d`) | R1-R Contract v4.1 | Status |
| --- | --- | --- | --- | --- | --- |
| `NORMAL` | Control | Valid 7-CLI observations | `PASS` | `PASS` | Verified |
| `CE-01` | `R1Q-GPT-QA-01` | Missing `invoked_subcommand` | `PASS` (repro `True`) | `FAIL` (`TRACE_MISSING_OR_INVALID_SUBCOMMAND`) | **CLOSED** |
| `CE-02` | `R1Q-GPT-QA-02` | Unrelated checkpoint path | `PASS` (repro `True`) | `FAIL` (`TRACE_CHECKPOINT_PATH_MISMATCH_VS_BARRIER`) | **CLOSED** |
| `CE-03` | `R1Q-GPT-QA-02` | Missing checkpoint path | `PASS` (repro `True`) | `FAIL` (`TRACE_MISSING_OR_INVALID_OBSERVED_CHECKPOINT_PATH`) | **CLOSED** |
| `CE-04` | `R1Q-GPT-QA-03` | Reversed call stack | `PASS` (repro `True`) | `FAIL` (`TRACE_TERMINAL_FRAME` + `CALL_ORDER`) | **CLOSED** |
| `CE-05` | `R1Q-GPT-QA-03` | Unhashable dict/list stack | `TypeError` (repro `True`) | `FAIL` (`TRACE_INVALID_CALL_FRAME_ELEMENT_TYPE`) | **CLOSED** |

## Native Regression Summary
- **WSL2 POSIX + KiCad 9.0.9**: `verify_v327_offline.py --profile posix_kicad9` → **`PASS (rc=0)`** (7/7 negative binding with independent checkpoint/barrier injection + live argv subcommand + ordered call chain, live wrong-permission counterexample, 7/7 fault-free positive controls); `test_offline_kit_contract.py` → **`30/30 PASS`**; `EDGE-01` 5-timepoint invariants all `true`, `EDGE-02` runtime callers `0`.
- **Windows 11 NTFS**: `verify_v327_offline.py --profile windows_ntfs` → **`PASS (rc=0)`** (`PROOF-04` + Windows prod block); `test_offline_kit_contract.py` → **`30/30 PASS`**; `EDGE-01` isolated invariants all `true`.
- **Boundaries Preserved**: Stage 1 recommended ONLY (`self_activated_by_qa=false`), Stages 2–7 / INFRA / Windows prod `BLOCKED`, real physical power-loss `NOT_RUN`, raw `36/38` vs QA `38/38` & historical Central `18/20` preserved, R1-Q power suite NOT repeated.
