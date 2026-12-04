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

# Run cross-branch IC01 (81b03afa) contract & WAIT_INPUT audit
PYTHONPATH=engineering/qa python -m zyd_qa interface-check --repo . --profile ic01

# One-click full package validation (Windows PowerShell)
powershell -ExecutionPolicy Bypass -File engineering/qa/scripts/run_qa_oneclick.ps1 -Package "D:\ZYD-Toolchain\ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package"
```

## Layout

- `QA_ADMISSION.json` — Official `01_QA` IC01 admission record (`A0` joint countersign, `KiCad 9.0.9` verified parameter lock, `HALO v3.0.0` independent admission & 5 proven defects, historical patch ruling, `00` ECO 36-part & SPICE audit, `WAIT_INPUT` handoff checklist)
- `VALIDATION_API.md` — Authoritative CLI & Python API specification (`v2.0.0`, owned exclusively by `01_QA`)
- `zyd_qa/` — Core package (`models`, `provenance`, `sexp`, `parsers/`, `checks/`, `runner`, `cli`)
  - `checks/patch_admission.py` — Phase-A/C/D target SHA binding, copper/component/coord/netlist/keepout/whitelist/008004/power-HS audit, atomic fail-closed staging
  - `checks/kicad_native_pipeline.py` — Uniform KiCad 9 `pcbnew.ZONE_FILLER` + CLI DRC + `--schematic-parity` + isolated read-only KiCad 10 cross-check
  - `checks/drc_erc.py` — Real DRC/ERC JSON categorizer, schematic-parity classifier, normalized violation ID comparator
  - `checks/spice_audit_r3.py` — M09 dual criterion, TB5/EXT1 sampling & `TMAX/2` convergence, PZ3 unproven-zero guard, TB7 UVLO audit
  - `checks/interface_audit.py` — Read-only cross-branch pinned commit (`r3` & `ic01`) & `WAIT_<artifact>` handoff audit
- `scripts/` — One-click entrypoints (`run_qa_oneclick.py`, `.ps1`, `.sh`)
- `schemas/` — `qa_report_v1.schema.json` (`1.0.0`) & `qa_report_v2.schema.json` (`2.0.0`)
- `examples/` — Runnable CLI, Python API (`example_python_api.py`, `example_qa02_admission.py`), and Agent 6 JLCEDA export samples
- `tests/` — 41 automated tests (30 QA-01 preserved + 11 QA-02/IC01 isolated `/tmp` fault-injection & gate tests)
- `evidence/` — QA-01 baseline evidence + QA-02 R3 & IC01 verification evidence (`QA02_SHA256SUMS.txt` covers 100% of files)
