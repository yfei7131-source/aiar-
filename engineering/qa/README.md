# ZYD HALO QA-01 (`engineering/qa/`)

Engineering quality checker and automated acceptance suite for ZYD HALO (KiCad, ngspice, FreeCAD, BOM, and verifiable EasyEDA Pro / JLCEDA artifacts).

## Quickstart

```bash
# Run automated unit, fault-injection, and regression tests
python -m unittest discover -s engineering/qa/tests -v

# Detect local native / WSL2 tools
PYTHONPATH=engineering/qa python -m zyd_qa detect-tools

# Run Python API example
python engineering/qa/examples/example_python_api.py

# One-click validation on an engineering package (Windows PowerShell)
powershell -ExecutionPolicy Bypass -File engineering/qa/scripts/run_qa_oneclick.ps1 -Package "D:\ZYD-Toolchain\ZYD_HALO_INT-02-CR01-R5-R6-R1_MASTER_Package"
```

## Layout

- `zyd_qa/` — Core package (`models`, `provenance`, `sexp`, `parsers/`, `checks/`, `runner`, `cli`)
- `scripts/` — One-click entrypoints (`run_qa_oneclick.py`, `.ps1`, `.sh`)
- `schemas/qa_report_v1.schema.json` — Versioned JSON output schema (`1.0.0`)
- `VALIDATION_API.md` — Stable CLI & Python API specification (parameters, I/O, exit codes, limits)
- `examples/` — Runnable CLI, Python API, and Agent 6 JLCEDA export samples
- `tests/` — Normal, fault-injected, and historical regression tests
- `evidence/` — Recorded baseline provenance (paths/commit/SHA256), real R5-R6-R1 MASTER & R5-R5 diff outputs, live one-click run summary, and test logs
