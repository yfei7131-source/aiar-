# ZYD HALO QA-01 Validation API (`v1.0.0`)

Interface specification for Agent 0 (Master Engineering), Agent 4 (Simulation/Verification), Agent 6 (EDA Interface), and CI callers.

- **Package root**: `engineering/qa/` (pure Python 3.9+ stdlib, zero mandatory external packages)
- **Schema version**: `1.0.0` (`schemas/qa_report_v1.schema.json`)
- **Read-only guarantee**: Never modifies input schematics, PCBs, BOMs, SPICE files, or EasyEDA project databases.

---

## 1. Exit Codes & Canonical Statuses

| Status | Exit Code | Meaning |
| --- | :---: | --- |
| `PASS` | `0` | All mandatory checks executed and passed (never emitted if any mandatory check is non-PASS or if 0 mandatory checks exist). |
| `FAIL` | `1` | One or more mandatory checks failed, DRC/ERC error occurred, ngspice `.meas`/solver failed, CAD collision occurred, or anti-gaming diff failed. |
| `NOT_RUN` | `2` | Required check or native tool was not executed and no blocking error occurred. |
| `BLOCKED` | `3` | Required tool missing/uninstalled, runtime import/crash error, or subprocess timeout prevented verification. |
| `UNKNOWN` | `4` | Unprovable state or zero mandatory checks; heuristic prechecks never substitute for native verification. |
| *(CLI error)* | `10` | Invalid CLI arguments, missing input file, or unsupported file format. |

Priority for overall rollup across mandatory checks: `FAIL > BLOCKED > NOT_RUN > UNKNOWN > PASS`.

---

## 2. CLI Interface

Invoke via `PYTHONPATH=engineering/qa python -m zyd_qa <subcommand> [options]` or `python engineering/qa/scripts/run_qa_oneclick.py <subcommand> [options]`.

### 2.1 `validate` (One-Click Full Verification)

```text
python -m zyd_qa validate --package <dir> [options]
```

| Parameter | Required | Default | Description |
| --- | :---: | --- | --- |
| `--package <dir>` | Yes | — | Engineering package root (e.g. R5-R6-R1 MASTER). |
| `--out-dir <dir>` | No | `./QA_RUN_<ts>` | Directory for archived inputs, raw tool logs, report JSON, `RESULTS_SHA256SUMS.txt`. |
| `--baseline <dir>` | No | `None` | Baseline package root for anti-gaming diff guard. |
| `--no-native-exec` | No | `False` | Skip invoking native tools; read existing dirs via `--*-results-dir`. |
| `--kicad-results-dir <dir>` | No | `None` | Existing KiCad DRC/ERC JSON directory (used with `--no-native-exec`). |
| `--spice-results-dir <dir>` | No | `None` | Existing ngspice log/wrdata directory (used with `--no-native-exec`). |
| `--cad-results-dir <dir>` | No | `None` | Existing FreeCAD report directory (used with `--no-native-exec`). |
| `--timeout <sec>` | No | `180` | Per-task subprocess timeout in seconds. |
| `--no-zip` | No | `False` | Skip packing `<out-dir>.zip`. |
| `--kicad-cli / --ngspice / --freecad <path>` | No | auto | Explicit tool binary paths (else auto-detected on PATH / Windows / WSL2). |
| `--no-wsl` | No | `False` | Disable Windows-to-WSL2 tool bridge detection. |
| `--allow-passive-ic-pins` | No | `False` | Downgrade all-passive active IC pins from `error` to `warning`. |
| `--allow-copperless` | No | `False` | Downgrade non-critical copperless multi-pad nets from `error` to `warning`. |
| `--fail-on-unconnected` | No | `False` | Fail KiCad DRC when `unconnected_items > 0` (fab-readiness mode). |
| `--no-extended-spice` | No | `False` | Gate SPICE T02 on historical 16 metrics only (exclude EXT1..EXT5). |
| `--skip-manifest` | No | `False` | Skip `MANIFEST.json` SHA-256 verification. |
| `--out <file>` | No | stdout | Write versioned JSON report to file. |
| `--quiet` | No | `False` | Suppress stdout JSON output. |

Outputs written to `--out-dir`:
- `QA_VALIDATION_REPORT.json` — Versioned `v1.0.0` report.
- `executed_inputs/` — Exact copy of executed inputs.
- `raw_outputs/{kicad,spice,freecad}/` — Native logs and JSON/waveform outputs.
- `RESULTS_SHA256SUMS.txt` — SHA-256 of every output file.
- `<out-dir>.zip` (unless `--no-zip`).

### 2.2 `audit` (Static Audit & Cross-Domain Consistency)

```text
python -m zyd_qa audit --sch <f> --pcb <f> [--dru <f>] [--bom <f>] [--spice-lib <f>] [--sync-matrix <f>] [--out <f>]
```

- Repeatable `--sch` and `--pcb` paired by filename stem (or single 1:1 pair).
- Checks: empty/formal schematic, detached & single-ended dangling labels, unconnected pins, all-passive active ICs, power device pinout/pin-count, copperless multi-pad nets, DRU dead-net rules, SCH↔PCB↔BOM↔SPICE consistency.

### 2.3 `drc-erc` (Real KiCad DRC/ERC JSON Analyzer)

```text
python -m zyd_qa drc-erc (--dir <dir> | --drc <f> ... | --erc <f> ...) [--no-probes] [--fail-on-unconnected] [--out <f>]
```

- Indexes violations by severity, bucket (`short`, `rule_error`, `warning`, `exclusion`, `unconnected`, `schematic_parity`), type, coordinates (`{x, y}`), component RefDes, and net name.

### 2.4 `diff` (Engineering Diff & Anti-Gaming Guard)

```text
python -m zyd_qa diff [--base-pcb <f> --cand-pcb <f> [--base-drc <f> --cand-drc <f>]]
                      [--base-dru <f> --cand-dru <f>] [--base-pro <f> --cand-pro <f>]
                      [--base-spice <f> --cand-spice <f>] [--base-cad <f> --cand-cad <f>] [--out <f>]
```

- Detects deleted footprints/tracks/vias, wiped pad nets, fake DRC/unconnected improvement, relaxed `.kicad_pro`/`.kicad_dru` minimums, downgraded rule severities, altered SPICE stimuli/loads/`.tran`/`.meas`, and increased CAD `excluded_pairs`.

### 2.5 `native-check` (Unified KiCad / ngspice / FreeCAD Result Evaluator)

```text
python -m zyd_qa native-check [--kicad-dir <dir>] [--spice-dir <dir>] [--cad-dir <dir>] [--use-r5r5-baselines] [--out <f>]
```

### 2.6 `jlceda` (EasyEDA Pro / JLCEDA Verifiable Artifact Check)

```text
python -m zyd_qa jlceda --input <path> [--bom <csv>] [--out <f>]
```

- Accepted `--input`: `.epro2` (ZIP V3 log), `.eprj3` (unpacked V3 log dir), `.eprj2` (read-only SQLite V3 log), or Agent 6 JSON export (`format: "jlceda_export_v1"`, see `examples/sample_agent6_jlceda_export.json`).

### 2.7 `detect-tools`

```text
python -m zyd_qa detect-tools [--no-wsl]
```

---

## 3. Python API

```python
import sys
from pathlib import Path
sys.path.insert(0, "engineering/qa")

from zyd_qa import (
    SCHEMA_VERSION, Status, ValidationReport,
    detect_tools, run_oneclick_validation,
    audit_schematic, audit_pcb, audit_dru_coverage,
    check_sch_pcb_consistency, check_bom_consistency, check_spice_hw_consistency,
    check_jlceda_project,
    analyze_drc_json, analyze_erc_json, check_kicad_drc_erc_suite,
    diff_pcb_pair, diff_rules, diff_spice_stimulus, diff_package_suite,
    evaluate_native_kicad, evaluate_native_ngspice, evaluate_native_freecad,
)
```

- Every checker returns `CheckResult` (or `List[CheckResult]`).
- Wrap into `ValidationReport(command=..., checks=[...])`, then call `.to_dict()`, `.overall_status`, `.exit_code`.
- `run_oneclick_validation(package_root, out_dir=..., ...)` returns `(ValidationReport, artifacts_dict)`.

---

## 4. Output JSON Structure (`v1.0.0`)

Top-level fields (enforced by `schemas/qa_report_v1.schema.json`):

```json
{
  "schema_version": "1.0.0",
  "tool_version": "1.0.0",
  "generated_utc": "2026-12-04T08:00:00Z",
  "command": "validate",
  "overall_status": "PASS | FAIL | NOT_RUN | BLOCKED | UNKNOWN",
  "exit_code": 0,
  "provenance": { "package_root": "...", "git": {}, "manifest_verification": {}, "tasks": [] },
  "tools": { "kicad_cli": {}, "ngspice": {}, "freecad": {} },
  "summary": {
    "total_checks": 0,
    "mandatory_checks": 0,
    "checks_by_status": {},
    "mandatory_by_status": {},
    "total_error_findings": 0,
    "total_warning_findings": 0,
    "unknown_count": 0
  },
  "checks": [
    {
      "check_id": "STRING",
      "name": "STRING",
      "domain": "STRING",
      "mandatory": true,
      "status": "PASS | FAIL | NOT_RUN | BLOCKED | UNKNOWN",
      "proven_by": "native_tool | static_parser | diff_engine | unproven",
      "summary": "STRING",
      "metrics": {},
      "finding_counts": { "error": 0, "warning": 0, "info": 0 },
      "findings": [
        { "code": "...", "severity": "error|warning|info", "category": "...", "message": "...", "board": "...", "component": "...", "net": "...", "pin": "...", "coord": {"x": 0.0, "y": 0.0} }
      ],
      "unknown_items": [],
      "inputs": [{ "path": "...", "exists": true, "size_bytes": 0, "sha256": "..." }]
    }
  ],
  "unknown_items": []
}
```

---

## 5. Limitations & Boundaries

1. **No heuristic substitution**: Static PCB/schematic/SPICE audits NEVER prove geometric clearance, short-free copper, full ERC, or dynamic transient electrical compliance. Those require native `kicad-cli`, `ngspice`, and `FreeCAD`.
2. **JLCEDA scope**: Reads native V3 log files (`.epro2`/`.eprj3`/`.eprj2` read-only) and Agent 6 JSON exports. Does not launch/control the EasyEDA Pro GUI or run EasyEDA's proprietary DRC engine; absent DRC/ERC reports in JLCEDA artifacts are explicitly recorded in `unknown_items`.
3. **Integrated BOM without RefDes**: Bulk passive BOM lines lacking explicit RefDes lists (e.g. `U5-23`, `U5-25`) are audited by aggregate count and flagged in `unknown_items` because 1:1 RefDes parity cannot be mathematically proven without RefDes enumeration.
4. **Power device pinout rules**: Datasheet pin-role validation covers ZYD HALO power-chain ICs (`SGM8199A2`, `TLV9041`, `TLV3201`, `DMP2160UW`, `DMG2301L`, `BAT54CT`, `MMDT3906V`, `BAT54T`); uncatalogued third-party ICs rely on SCH↔PCB consistency + native ERC.
5. **WSL2 bridge**: On Windows, WSL2 tool invocation translates drive paths (`D:\...` → `/mnt/d/...`); UNC network paths (`\\server\share`) are not supported by WSL bridge translation.
