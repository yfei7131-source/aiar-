# ZYD HALO — EDA Execution API & Agent 0 Integration Contract (`EDA_EXECUTION_API.md`)

- **Owner**: Agent 6 (`ZYD HALO EDA-01`, branch `agent/eda-01`)
- **Deliverable Root**: `engineering/eda/`
- **Target Consumer**: **Agent 0** (whole-machine hardware/PCB engineering execution on `R5-R6-R2` and subsequent revisions)
- **Quality & Mechanical Counterparts**:
  - **Agent 1 (`zyd_qa`, `agent/qa-01`)**: Independent quality auditing, anti-gaming PCB diff, rule threshold diff, native DRC/ERC regression checks.
  - **Agent 4 (`ME-01`, `mechanical/MECHANICAL_INTERFACE.json`)**: PCB outline envelopes, Z-height limits per X-zone, RF antenna keepout (`ANT1`), top-edge datum notch (`DN_PCB1_1`), and acoustic/connector clearances.
- **Governance Status**: `CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`

---

## 1. Recommended Tool Stack & Selection Rationale

| Role | Tool / Runtime | Version | Empirical Control Status | Rationale |
|---|---|---|---|---|
| **Primary Execution Engine** | **KiCad 9.0.9 Native (WSL Ubuntu-24.04)** — `/usr/bin/python3` (`pcbnew`) + `/usr/bin/kicad-cli` | `9.0.9` | **FULL HEADLESS** (`0` human interventions, `rc=0`) | Native format of R5-R6-R1 / R5-R6-R2 (zero conversion loss); full programmatic placement, 6-layer routing, POFV vias, native copper zone filling (`ZONE_FILLER`), Specctra DSN/SES, native DRC/ERC/Gerber; saves KiCad 9 format `(version 20241229)` readable by **both** KiCad 9.0.9 and KiCad 10.0.7. |
| **Auxiliary Cross-Verifier (Read-Only)** | **KiCad 10.0.7 Native (Windows)** — `D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin` | `10.0.7` | **HEADLESS READ-ONLY** | Useful for Windows-native read-only inspection & secondary DRC verification (`rc=0` on KiCad 9 files). **HARD PROHIBITION ON WRITE**: `pcbnew.SaveBoard()` in KiCad 10 upgrades `.kicad_pcb` to `(version 20260206)`, which **breaks KiCad 9.0.9 (`rc=3`)**. |
| **Auxiliary Reference Only (Blocked for Live Writes)** | **嘉立创EDA专业版 (`LCEDA-Pro`) + `easyeda-agent`** | `v41.2.1` / `v1.17.0` & `v1.20.0` | **LIVE CONNECTOR BLOCKED** (`windows: []`) | All 202 live actions require an active logged-in GUI/Web editor window (`needsWindow: true`) + manual `.eext` extension authorization. Offline Go solver (`easyeda pcb route solve`) is restricted to **2-layer TOP/BOTTOM single-layer zero-via hops** (drops `386/1271` inner-layer tracks on PCB1, cannot route 6L HDI `In1..In4`, persists `0` copper). No verified lossless KiCad 9 ↔ EasyEDA Pro round-trip path exists; format conversion is **GATED OFF** per governance rules. |

---

## 2. Hard Engineering Invariants Enforced by the API

Every mutating command in `halo_eda_exec.py` enforces six non-negotiable guards:

1. **KiCad 9.0.9 Write Lock & Sidecar Preservation**: `pcbnew.SaveBoard()` in KiCad 9.0.9 automatically expands `.kicad_pro` on disk (`1189 B → 8427 B`). `halo_eda_exec.py`, `router_6l_hdi.py`, and `patch_engine.py` snapshot and restore exact original `.kicad_pro` and `.kicad_dru` bytes **after** saving, guaranteeing **byte-identical SHA-256** rule preservation.
2. **Zero Valid-Copper Deletion**: Existing tracks, vias, footprints, and pad-net bindings are strictly preserved (`100%` retention on routing runs; surgical `hole_clearance` relocation is logged explicitly with old/new coordinates and reconnected segments, preserving `100%` net continuity).
3. **Continuous 6-Layer HDI Clearance Verification**:
   - General clearance `>= 0.09 mm` (`+6 μm` safety margin in router)
   - RF named clearance (`RF_50OHM`, `RF_ANT`) `>= 0.12 mm`
   - Power bus (`VBUS_5V_MAIN`, `VSYS_TRUNK`) width `>= 0.18 mm`, clearance `>= 0.15 mm`
   - Through-via (`0.35 mm` OD / `0.20 mm` drill): enforces **drill-to-copper `hole_clearance >= 0.20 mm`** (`0.10 + 0.20 = 0.300 mm` center-to-copper across **all 6 copper layers** — stricter than copper-to-copper `0.175 + 0.09 = 0.265 mm`) AND **`hole_to_hole >= 0.25 mm`** (`>= 0.450 mm` center-to-center even between same-net vias!)
   - Copper-to-edge clearance `>= 0.20 mm` (new copper zones inset `>= 0.30 mm` to also satisfy Agent 4's `0.25 mm` advisory!)
4. **Mechanical Interface Enforcement**: Checks component heights per X-zone, dual-side stackup overlap, PCB outline boundaries, `ANT1` RF radiation keepout (`X=[0, 5.25], Y=[0, 4.10]`), and Agent 4's top-edge datum alignment notch `DN_PCB1_1` (`X=[18.65, 20.35], Y=[0, 0.70]`) — automatically carving notched copper-zone polygons around `DN_PCB1_1`.
5. **Dual QA Gate (`Agent 1 zyd_qa` + Native KiCad 9.0.9 DRC/ERC)**: Directly invokes Agent 1's `python3 -m zyd_qa diff` when available (falling back cleanly to native KiCad 9.0.9 DRC/ERC + structural diff if absent).
6. **Transactional Rollback**: `place` and `apply-patch` automatically roll back to exact pre-edit bytes on any new DRC error, short, rule drift, or mechanical violation.

---

## 3. Callable CLI & Python API Specification

### Entrypoints
- **WSL / Linux (Native KiCad 9.0.9 Python)**:
  ```bash
  python3 engineering/eda/tools/halo_eda_exec.py <subcommand> [options]
  ```
- **Windows Wrapper (Auto-maps Windows paths to WSL KiCad 9.0.9)**:
  ```cmd
  .\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.cmd <subcommand> [options]
  ```
  (Or `powershell -NoProfile -ExecutionPolicy Bypass -File .\engineering\eda\skills\halo-eda-executor\scripts\invoke_eda_exec.ps1 <subcommand> [options]`)

### Subcommand Reference

#### 3.1 `probe` — Verify Runtime, Capabilities & Agent 1 Hook
```bash
python3 engineering/eda/tools/halo_eda_exec.py probe [--qa-repo <path>]
```
Returns JSON confirming `pcbnew_version == "9.0.9"`, `kicad_cli_version`, `zone_creation_and_fill`, `specctra_dsn_export`, and `agent1_qa_interface.status` (`READY` / `NOT_READY_FALLBACK_NATIVE_KICAD`).

#### 3.2 `inspect` — Board Anatomy & Region Ratline Inventory
```bash
python3 engineering/eda/tools/halo_eda_exec.py inspect <board.kicad_pcb> \
  [--region "xmin,ymin,xmax,ymax"] [--with-drc]
```
Returns board bounding box, copper stackup, footprint/track/via/zone counts, per-layer track utilization, and (with `--with-drc`) exact native KiCad 9.0.9 DRC summary + region-scoped unconnected ratlines grouped by net.

#### 3.3 `check-mech` — Mechanical Interface Compliance Guard
```bash
python3 engineering/eda/tools/halo_eda_exec.py check-mech <board.kicad_pcb> \
  [--mech-spec <path/to/MECHANICAL_INTERFACE.json>] \
  [--region "xmin,ymin,xmax,ymax"] [--out <report.json>]
```
- Natively parses Agent 4's `ZYD_HALO_MECHANICAL_INTERFACE_v1.0` schema (`component_height_limits`, `rf_antenna_keepout`, `edge_datum_notches`, `stackup_spec`) as well as R5-R6-R1 CAD defaults.
- Exit code `0` on `passed: true`, exit code `2` on any violation.

#### 3.4 `place` — Transactional Footprint Placement / Rotation
```bash
python3 engineering/eda/tools/halo_eda_exec.py place <board.kicad_pcb> \
  --ref <REFDES> (--x <mm> --y <mm> | --dx <mm> --dy <mm>) [--rot <deg>] \
  [--out <out.kicad_pcb>] [--mech-spec <json>] [--dry-run]
```
- Saves to `--out`, verifies `check-mech` AND native KiCad 9.0.9 DRC (`shorts == 0` and `errors <= before`), and automatically rolls back on any violation.

#### 3.5 `route-region` — 6-Layer HDI Escape, Routing, Copper Pour & `hole_clearance` Repair
```bash
python3 engineering/eda/tools/halo_eda_exec.py route-region \
  --input <in.kicad_pcb> \
  --output <out.kicad_pcb> \
  --region "xmin,ymin,xmax,ymax" \
  [--nets "NET1,NET2"] [--exclude-nets "NET3"] \
  [--add-gnd-zones "In2.Cu"] \
  [--repair-hole-clearance] \
  [--grid-step 0.05] [--max-states 65000] \
  [--mech-spec <json>] \
  [--export-patch <patch.json>] [--patch-name <name>] \
  [--report <run_report.json>]
```
- Executes: (0) optional micro-step surgical `hole_clearance` via relocation (`0.02 mm` spiral + stretched/bridged track reconnection), (1) optional keepout-notched inner `GND` copper zone (`ZONE_FILLER`) + 1-seg/L-stub stitching vias, (2) multi-pass 6-layer obstacle-aware A* routing across geometric connectivity islands with `0.025 mm` fine-grid fallback for congested short hops, (3) zone refill + KiCad 9 save + sidecar preservation + native DRC + mechanical verification + portable patch export.

#### 3.6 `export-patch` & `apply-patch` — Selective Portable Patch Replay (`halo_eda_patch_v1`)
```bash
# Export portable delta between any before/after PCB pair
python3 engineering/eda/tools/halo_eda_exec.py export-patch \
  --before <base.kicad_pcb> --after <routed.kicad_pcb> \
  --out <delta.json> --name <patch_name> [--region "xmin,ymin,xmax,ymax"]

# Preview (dry-run) or selectively apply onto Agent 0's active R5-R6-R2 PCB
python3 engineering/eda/tools/halo_eda_exec.py apply-patch \
  --target <active_r6r2.kicad_pcb> \
  --patch <engineering/eda/patches/region_b_power_patch.json> \
  [--out <candidate_r6r2.kicad_pcb>] \
  [--nets "SW_3V3,3V3,VBUS_5V,GND"] \
  [--no-zones] [--no-relocations] [--dry-run]
```
- Performs continuous clearance conflict preflight against the target board's live copper (skipping conflicting items cleanly rather than creating shorts), refills copper zones, restores `.kicad_pro`/`.kicad_dru`, runs native KiCad 9.0.9 DRC, and **automatically rolls back** if any short or DRC error regression appears.

#### 3.7 `check-drc` — Dual Quality Gate (Agent 1 `zyd_qa` + Native KiCad 9.0.9 DRC)
```bash
python3 engineering/eda/tools/halo_eda_exec.py check-drc \
  --before <base.kicad_pcb> --after <cand.kicad_pcb> \
  --out-dir <qa_out_dir> [--region "xmin,ymin,xmax,ymax"] \
  [--qa-repo <path/to/engineering/qa>] \
  [--allow-track-mod 0] [--allow-via-reloc 0]
```
- Directly invokes Agent 1's `python3 -m zyd_qa diff` (producing `agent1_zyd_qa_diff.json`), runs native KiCad 9.0.9 DRC (`drc_before.json`, `drc_after.json`), computes exact structural diff (`tracks`, `vias`, `zones`, `footprints`, `pad_nets`, `.kicad_dru`/`.kicad_pro` SHA-256), and emits `qa_diff_report.json`.

#### 3.8 `edit-sch` — Safe Schematic Inspection & Label Edit with Native ERC Gate
```bash
python3 engineering/eda/tools/halo_eda_exec.py edit-sch <board.kicad_sch> \
  [--rename-label "OLD=NEW"] [--out <out.kicad_sch>] [--dry-run]
```

---

## 4. Python Library Import Contract (Direct Call from Agent 0 Scripts)

Agent 0 scripts running under WSL KiCad 9.0.9 Python can import the toolkit directly:

```python
import sys
from pathlib import Path
sys.path.insert(0, "/path/to/repo/engineering/eda/tools")

from router_6l_hdi import execute_region_routing
from patch_engine import export_patch, apply_patch
from mechanical_guard import check_board_mechanical
from qa_bridge import verify_before_after
```

---

## 5. Pre-Built Selective Patches Ready for Agent 0 Review

Do **NOT** merge `engineering/eda/benchmarks/*/*.kicad_pcb` directly over `R5-R6-R2`. Instead, inspect and selectively apply our verified JSON patches (`halo_eda_patch_v1`) with `--dry-run` first:

| Patch File | Scope | Contents | Safe Usage on R5-R6-R2 |
|---|---|---|---|
| `engineering/eda/patches/region_a_high_density_patch.json` | Region A (`X=5.0..17.5 mm`) | `U1`/FPC/`U2`/`U3` 6L routing + `In2.Cu` `GND` zone (`X=5.35..17.35`, avoids `ANT1`) + `GND` stitching vias | `apply-patch --dry-run` first; filter with `--nets` if Agent 0 already routed specific signals |
| `engineering/eda/patches/region_b_power_patch.json` | Region B (`X=17.5..31.5 mm`) | `3/3` surgical `hole_clearance` via micro-relocations (`0.02 mm`) + `SW_3V3`/`3V3`/`VBUS_5V`/`G_CHG`/`G_DSG`/`GND` routing + `DN_PCB1_1`-notched `In2.Cu` `GND` zone | Can apply `--no-zones` or `--nets` selectively; relocations auto-skip if Agent 0 already moved those vias |
| `engineering/eda/patches/combined_ab_patch.json` | Regions A+B (`X=5.0..31.5 mm`) | Composed verified union of Region B + Region A (`0` conflicts, `0` regressions) | Reference combined delta; review diff before selective adoption |

---

## 6. Agent Skill Package

Installable/reusable Skill for Agent 0 lives at:
- `engineering/eda/skills/halo-eda-executor/SKILL.md`
- `engineering/eda/skills/halo-eda-executor/references/kicad9-safety-rules.md`
- `engineering/eda/skills/halo-eda-executor/references/routing-playbooks.md`
- `engineering/eda/skills/halo-eda-executor/scripts/invoke_eda_exec.ps1`
