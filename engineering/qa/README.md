# ZYD HALO QA-01 / QA-02 (`engineering/qa/`)

Independent engineering verification, Phase-A atomic patch admission, uniform KiCad 9/10 native DRC+parity pipeline, R3 SPICE audit, and cross-branch contract acceptance suite for ZYD HALO.

## Quickstart

```bash
# Run all 40 unit, fault-injection, and historical regression tests
python -m unittest discover -s engineering/qa/tests -v

# Detect local native / WSL2 tools
PYTHONPATH=engineering/qa python -m zyd_qa detect-tools

# Run QA-02 atomic patch admission & normalized DRC diff example
python engineering/qa/examples/example_qa02_admission.py

# Run QA-01 JLCEDA Python API example
python engineering/qa/examples/example_python_api.py

# Run cross-branch pinned contract & R3 WAIT handoff audit
PYTHONPATH=engineering/qa python -m zyd_qa interface-check --repo .

# One-click full package validation (Windows PowerShell)
powershell -ExecutionPolicy Bypass -File engineering/qa/scripts/run_qa_oneclick.ps1 -Package "D:\ZYD-Toolchain\ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package"
```

## Layout

- `zyd_qa/` — Core package (`models`, `provenance`, `sexp`, `parsers/`, `checks/`, `runner`, `cli`)
  - `checks/patch_admission.py` — Phase-A/C/D target SHA binding, copper/component/coord/netlist/keepout/whitelist/008004/power-HS audit, atomic fail-closed staging
  - `checks/kicad_native_pipeline.py` — Uniform KiCad 9 `pcbnew.ZONE_FILLER` + CLI DRC + `--schematic-parity` + isolated read-only KiCad 10 cross-check
  - `checks/drc_erc.py` — Real DRC/ERC JSON categorizer, schematic-parity classifier, normalized violation ID comparator
  - `checks/spice_audit_r3.py` — M09 dual criterion, TB5/EXT1 sampling & `TMAX/2` convergence, PZ3 unproven-zero guard, TB7 UVLO audit
  - `checks/interface_audit.py` — Read-only cross-branch pinned commit & `WAIT_<artifact>` handoff audit
- `scripts/` — One-click entrypoints (`run_qa_oneclick.py`, `.ps1`, `.sh`)
- `schemas/` — `qa_report_v1.schema.json` (`1.0.0`) & `qa_report_v2.schema.json` (`2.0.0`)
- `VALIDATION_API.md` — Authoritative CLI & Python API specification (`v2.0.0`, owned exclusively by `01_QA`)
- `examples/` — Runnable CLI, Python API (`example_python_api.py`, `example_qa02_admission.py`), and Agent 6 JLCEDA export samples
- `tests/` — 40 automated tests (30 QA-01 preserved + 10 QA-02 isolated `/tmp` fault-injection & gate tests)
- `evidence/` — QA-01 R5-R6-R1 baseline evidence + QA-02 R3 verification evidence:
  - `A0_PCB2_LINEAGE_AND_WARNINGS_TRUTH_TABLE.{json,md}`
  - `A_EDA02_ADMISSION_AND_REPLAY_AUDIT.json`
  - `R2_SPICE_M09_TB5_PZ3_TB7_AUDIT.json`
  - `CROSS_BRANCH_INTERFACE_AND_WAITS.json`
  - `QA02_GATES_38_RECOMMENDATIONS.json`
  - `QA02_TEST_EXECUTION_LOG.txt`
