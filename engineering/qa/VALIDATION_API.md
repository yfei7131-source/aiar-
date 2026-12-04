# ZYD HALO QA-01 / QA-02 Validation API (`v2.0.0`)

Interface specification for Agent 0 (`00_MASTER`), Agent 2 (`FW`), Agent 3 (`SW`), Agent 4 (`ME`), Agent 5 (`SCM`), Agent 6 (`EDA`), and CI callers.

- **Sole owner / writer**: `01_QA` (`engineering/qa/VALIDATION_API.md`)
- **Package root**: `engineering/qa/` (pure Python 3.9+ stdlib, zero mandatory external packages)
- **Schema version**: `2.0.0` (`schemas/qa_report_v2.schema.json`; backward-compatible with `1.0.0` via `COMPATIBLE_SCHEMA_VERSIONS = ("1.0.0", "2.0.0")`)
- **Read-only & atomic guarantee**: Never modifies original schematics, PCBs, BOMs, SPICE files, or EasyEDA databases. Patch admission stages all mutations in isolated `/tmp` and writes `--promote-out` atomically **only** when every mandatory check returns `PASS` (zero disk writes on any failure).

---

## 1. Exit Codes & Canonical Statuses

| Status | Exit Code | Meaning |
| --- | :---: | --- |
| `PASS` | `0` | All mandatory checks executed and passed (never emitted if any mandatory check is non-PASS, if 0 mandatory checks exist, or solely because an external script exited `0`). |
| `FAIL` | `1` | One or more mandatory checks failed: hash mismatch, DRC/ERC error, normalized violation regression, locked-copper/whitelist/keepout/component/netlist tampering, forbidden `008004`, SPICE `.meas`/convergence/sampling/unproven-zero failure, unapproved threshold promotion, CAD collision, or anti-gaming diff failure. |
| `NOT_RUN` | `2` | Required check or native tool was not executed and no blocking error occurred. |
| `BLOCKED` | `3` | Required tool missing/crash/timeout, required `--schematic-parity` unavailable, or pending cross-window `WAIT_<artifact>` dependency prevented verification. |
| `UNKNOWN` | `4` | Unprovable state or zero mandatory checks; heuristic prechecks never substitute for native verification. |
| *(CLI error)* | `10` | Invalid CLI arguments, missing input file, or unsupported file format. |

Priority for overall rollup across mandatory checks: `FAIL > BLOCKED > NOT_RUN > UNKNOWN > PASS`.

---

## 2. CLI Interface

Invoke via `PYTHONPATH=engineering/qa python -m zyd_qa <subcommand> [options]` or `python engineering/qa/scripts/run_qa_oneclick.py <subcommand> [options]`.

### 2.1 `admit-patch` *(QA-02 Phase-A/C/D Atomic Patch Admission Gate)*

```text
python -m zyd_qa admit-patch --base-pcb <f> --cand-pcb <f> [options]
```

| Parameter | Required | Default | Description |
| --- | :---: | --- | --- |
| `--base-pcb <f>` | Yes | — | Locked baseline `.kicad_pcb` (never modified). |
| `--cand-pcb <f>` | Yes | — | Candidate patched `.kicad_pcb` to verify. |
| `--promote-out <f>` | No | `None` | Output path written via atomic staging **only if** all mandatory admission checks return `PASS`. |
| `--expected-hashes-json <f>` | No | `None` | JSON declaring expected target hashes (`pcb_sha256`, `sch_sha256`, `netlist_sha256`, `dru_sha256`, `pro_sha256`, `fp_lib_table_sha256`, `sym_lib_table_sha256`, `footprints_tree_sha256`, `symbols_tree_sha256`, `process_manifest_sha256`). |
| `--base-sha256 <hex>` | No | `None` | Shorthand for `--expected-hashes-json` with `{"pcb_sha256": "<hex>"}`. |
| `--whitelist-nets <csv>` | No | `None` | Comma-separated approved nets; touching any net outside the whitelist fails (`OUT_OF_WHITELIST_NET`). |
| `--locked-nets <csv>` | No | `None` | Comma-separated locked-copper nets; removing/modifying any copper fails (`LOCKED_COPPER_VIOLATION`). |
| `--base-drc / --cand-drc <f>` | No | `None` | Precomputed KiCad DRC JSON files for normalized violation ID comparison. |
| `--run-native-kicad9` | No | `False` | Run uniform KiCad 9 `pcbnew.ZONE_FILLER` + CLI DRC + `--schematic-parity` on both base and candidate in isolated `/tmp`. |
| `--no-parity` | No | `False` | Disable mandatory `--schematic-parity` requirement (default: required; missing schematic returns `BLOCKED`). |
| `--fail-on-existing-parity` | No | `False` | Fail on pre-existing schematic parity violations (normalized diff **always** fails on any parity increase). |
| `--strict-power-width` | No | `False` | Escalate power-rail trace width below `0.25 mm` from `warning` to `error`. |
| `--board <name>` / `--out <f>` / `--quiet` | No | — | Board label, output JSON file, suppress stdout. |

Checks enforced:
1. Pre-flight SHA-256 verification across all declared target PCB/SCH/canonical-netlist/DRU/PRO/lib-tables/lib-trees/process inputs (rejects immediately before staging or execution).
2. Exhaustive board mutation audit: every added/deleted/modified track, via, copper zone, keepout/rule-area zone, component RefDes/value/footprint/x/y/rotation/layer, and pad-to-net assignment; locked-copper protection and approved-net whitelist.
3. Forbidden passive redline (`008004` strictly rejected) + power-rail minimum width + differential-pair intra-pair skew audit.
4. Normalized DRC violation ID comparison (via `--base-drc`/`--cand-drc` or `--run-native-kicad9`).
5. Independent verdict: an external patch script returning exit code `0` NEVER overrides any failed admission check.

### 2.2 `kicad-pipeline` *(QA-02 Uniform KiCad 9 Fill+DRC+Parity + Isolated Read-Only KiCad 10)*

```text
python -m zyd_qa kicad-pipeline --pcb <f> --out-dir <dir> [options]
```

| Parameter | Required | Default | Description |
| --- | :---: | --- | --- |
| `--pcb <f>` | Yes | — | Input `.kicad_pcb` (copied to isolated temp staging; original never modified). |
| `--out-dir <dir>` | Yes | — | Directory for filled verification copy (`*_filled_k9_verify.kicad_pcb`) and DRC JSON outputs. |
| `--sch / --pro / --dru <f>` | No | auto | Companion schematic/project/DRU overrides (auto-discovered beside `--pcb`). |
| `--footprints-dir / --symbols-dir <dir>` | No | auto | Companion `footprints/` and `symbols/` dirs preserving `${KIPRJMOD}/../footprints` resolution. |
| `--no-parity` | No | `False` | Allow running without `--schematic-parity` (default: required; unavailable returns `BLOCKED`, never plain DRC PASS). |
| `--warn-only-parity` | No | `False` | Keep parity counts in metrics/breakdown without failing check on pre-existing baseline parity errors. |
| `--fail-on-unconnected` | No | `False` | Fail when `unconnected_items > 0`. |
| `--kicad10-crosscheck` | No | `False` | Run isolated Windows KiCad 10.0.7 read-only cross-check (`--refill-zones`, never `--save-board`, pre/post SHA verified identical). |
| `--timeout <sec>` / `--board` / `--out` / `--quiet` | No | `120` | Subprocess timeout, board label, JSON report path. |

Key rules:
- Dynamically inspects local `kicad-cli pcb drc --help`; **never** passes KiCad 10 `--refill-zones` to KiCad 9.
- Runs controlled `pcbnew.ZONE_FILLER` on the isolated KiCad 9 verification copy, saves that copy only, and records exact `pre_fill_sha256`, `post_fill_sha256`, and `library_resolution` flags.

### 2.3 `drc-diff` *(QA-02 Normalized Violation ID Comparator)*

```text
python -m zyd_qa drc-diff --base-drc <f> --cand-drc <f> [--board <name>] [--allow-warning-increase] [--allow-unconnected-increase] [--out <f>]
```

- Normalizes every violation to a deterministic fingerprint `(bucket, type, severity, components, nets, coord)` and compares multisets (not totals alone).
- Fails on: any new short (`shorting_items`), any new error violation ID (even if total errors stayed flat via error swap), increased `exclusions`, increased `warnings` (unless `--allow-warning-increase`), increased `unconnected_items` (unless `--allow-unconnected-increase`), or increased `schematic_parity`.

### 2.4 `spice-r3` *(QA-02 R3 SPICE Verification)*

```text
python -m zyd_qa spice-r3 --spice-dir <dir> [--tb5-cir <f>] [--pz3-json <f>] [--d08b-approved] [--run-tmax-halving] [--out <f>]
```

- **M09 dual criterion**: Evaluates historical `TB3-A` (44.96 Ω) and proposed `TB3-B` separately. While `--d08b-approved` is `False` (default), `TB3-A` failure governs overall status and flags any `T02_spice_16metrics_verification_summary.json` that self-promoted `overall_status = "PASS"`.
- **TB5/EXT1**: Verifies actual execution (`data_rows > 0`, `done_marker`, 0 failed `.meas`), `.meas` energy closure (`< 0.50%`), independent raw `wrdata` trapezoidal integral closure (`< 0.50%`), waveform window coverage & finiteness, optional live `ngspice` `TMAX/2` timestep-halving convergence (`ΔV <= 1.0 mV`), and logs averaged-duty behavioral macro applicability limits in `unknown_items`.
- **Sampling & zero-value proof**: Rejects missing logs/waveforms, NaN/Inf, uncovered criterion windows, insufficient samples (`>=50 pts/switching-cycle` enforced as initial lower bound only, never treated as a universal sufficiency proof without `TMAX/2`), and unproven `0.0` defaults (e.g., `r6r2_pz3_opt_corners_solved.json` `tail_std_mA == 0.0` without sample count/waveform provenance).
- **TB7 UVLO**: Flags baseline push-pull comparator UVLO reverse backfeed (`|I| > 100 mA`) vs open-drain candidate until hardware ECO closes it.

### 2.5 `interface-check` *(QA-02 Cross-Branch & Handoff WAIT Verifier)*

```text
python -m zyd_qa interface-check --repo <dir> [--profile r3|ic01] [--pinned-only] [--out <f>]
```

- `--profile r3` (default): Read-only `git show <commit>:<path>` audit of R2/R3-start pinned commits (`FW-01 <-> SW-01` protocol + all `verified_artifacts` SHA-256/byte counts, `ME-01`, `SCM-01` + `008004` screening, `EDA-01`/`EDA-02`).
- `--profile ic01`: Read-only audit across all 7 IC01 `AGENT_INDEX.json` (`81b03afa`) commits (`00_MASTER` shared contracts & contract↔BOM naming check, `FW-02 v1.1.0 <-> SW-02` alignment/lag check, `ME-02 v2.0`, `SCM-02` candidates + incremental ECO BOM + `008004`, `EDA-03` v3 tool hashes) and explicit `WAIT_INPUT` (`BLOCKED`, `exit_code=3`) tracking for IC01-2/3 (`WAIT_06_V3_SECURITY_FIX`, `WAIT_00_SNAP_1`, `WAIT_03_SW_FW02_V110_SYNC`, `WAIT_06_SNAP1_ROUTING_PATCH`, `WAIT_00_FINAL_CANDIDATE`).
- Independent tool admission decisions are recorded in `engineering/qa/QA_ADMISSION.json` (sole writer: `01_QA`).

### 2.6 QA-01 Core Subcommands *(Preserved 100% Compatible)*

- `validate --package <dir> [--out-dir <dir>] [--baseline <dir>] [--no-native-exec] [--timeout 180] [--no-zip] [--out <f>]` — One-click full validation, input archiving, `RESULTS_SHA256SUMS.txt`, and ZIP packaging.
- `audit --sch <f> --pcb <f> [--dru <f>] [--bom <f>] [--spice-lib <f>] [--sync-matrix <f>] [--out <f>]` — Static SCH/PCB/DRU/BOM/SPICE audit.
- `drc-erc (--dir <dir> | --drc <f> ... | --erc <f> ...) [--no-probes] [--fail-on-unconnected] [--out <f>]` — Real KiCad DRC/ERC JSON categorizer.
- `diff [--base-pcb <f> --cand-pcb <f>] [--base-drc <f> --cand-drc <f>] [--base-dru <f> --cand-dru <f>] [--base-pro <f> --cand-pro <f>] [--base-spice <f> --cand-spice <f>] [--base-cad <f> --cand-cad <f>]` — Engineering diff & anti-gaming guard.
- `native-check [--kicad-dir <dir>] [--spice-dir <dir>] [--cad-dir <dir>] [--use-r5r5-baselines]` — Unified KiCad / ngspice / FreeCAD evaluator.
- `jlceda --input <path> [--bom <csv>]` — EasyEDA Pro / JLCEDA `.epro2`/`.eprj3`/`.eprj2` or `jlceda_export_v1` JSON check.
- `detect-tools [--no-wsl]` — Native + WSL2 toolchain probe.

---

## 3. Python API

```python
import sys
from pathlib import Path
sys.path.insert(0, "engineering/qa")

from zyd_qa import (
    SCHEMA_VERSION, COMPATIBLE_SCHEMA_VERSIONS, Status, ValidationReport,
    detect_tools, run_oneclick_validation,
    # QA-01 static, consistency, DRC/ERC, diff, native, JLCEDA
    audit_schematic, audit_pcb, audit_dru_coverage,
    check_sch_pcb_consistency, check_bom_consistency, check_spice_hw_consistency,
    check_jlceda_project,
    analyze_drc_json, analyze_erc_json, check_kicad_drc_erc_suite,
    diff_pcb_pair, diff_rules, diff_spice_stimulus, diff_package_suite,
    evaluate_native_kicad, evaluate_native_ngspice, evaluate_native_freecad,
    # QA-02 Phase-A..E admission, uniform KiCad 9/10, normalized DRC, SPICE R3, cross-branch
    compute_canonical_netlist_sha256, compute_target_bundle_hashes,
    verify_patch_manifest_hashes, audit_board_mutation,
    audit_power_highspeed_and_passive_rules, admit_patch_atomic,
    inspect_kicad_cli_flags, detect_kicad10_readonly, run_kicad9_zone_fill_and_drc,
    classify_schematic_parity, normalize_drc_violations, compare_drc_normalized,
    audit_m09_dual_criterion, audit_waveform_sampling, audit_pz3_corners_report,
    audit_tb5_energy_and_convergence, audit_tb7_uvlo,
    PINNED_COMMITS_R3, verify_cross_branch_interfaces,
)
```

---

## 4. Output JSON Structure (`v2.0.0`)

Enforced by `schemas/qa_report_v2.schema.json` (superset of `schemas/qa_report_v1.schema.json`):

```json
{
  "schema_version": "2.0.0",
  "tool_version": "2.0.0",
  "generated_utc": "2026-12-04T13:00:00Z",
  "command": "admit-patch",
  "overall_status": "PASS | FAIL | NOT_RUN | BLOCKED | UNKNOWN",
  "exit_code": 0,
  "provenance": {},
  "tools": {},
  "summary": {
    "total_checks": 0,
    "mandatory_checks": 0,
    "checks_by_status": {},
    "mandatory_by_status": {},
    "total_error_findings": 0,
    "total_warning_findings": 0,
    "unknown_count": 0,
    "wait_count": 0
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
      "findings": [],
      "unknown_items": [],
      "inputs": [{ "path": "...", "exists": true, "size_bytes": 0, "sha256": "..." }]
    }
  ],
  "unknown_items": [],
  "waits": [
    {
      "wait_id": "WAIT_00_BASELINE_LOCK",
      "owner": "00_MASTER",
      "expected_artifact": "contracts/BASELINE_LOCK.json",
      "status": "BLOCKED",
      "reason": "..."
    }
  ]
}
```

---

## 5. Limitations & Boundaries

1. **No heuristic substitution**: Static audits NEVER prove geometric clearance, short-free copper, full ERC, schematic parity, or transient electrical compliance. Native `kicad-cli`, `pcbnew`, `ngspice`, and `FreeCAD` are mandatory.
2. **KiCad 9 vs KiCad 10**: KiCad 9.0.9 (`pcbnew.ZONE_FILLER` + CLI DRC + `--schematic-parity`) is the primary verification authority; KiCad 10.0.7 runs strictly as an isolated read-only cross-check and never writes back to KiCad 9 files.
3. **SPICE model applicability**: `TB5` uses an averaged-duty behavioral buck macro (`TPS62A01_CORE_R6R1`), valid for energy closure and low-frequency rail droop, NOT for 2.4 MHz switching ripple or inductor saturation. `>=50 pts/cycle` is an initial lower bound only; stiff/switching circuits require `TMAX/2` convergence proof.
4. **Governance & ownership**: `01_QA` never modifies formal schematics, PCBs, BOMs, MASTER packages, or `06_EDA` tool code, never approves `D08` thresholds, never alters the 38 historical gate statuses, and never freezes or releases fab/procurement.
5. **JLCEDA & WSL2 bridge**: JLCEDA verification reads native V3 log artifacts and Agent 6 JSON exports without driving EasyEDA Pro GUI. WSL2 path translation supports local drive paths (`C:\`, `D:\`) and does not support UNC network paths (`\\server\share`).
