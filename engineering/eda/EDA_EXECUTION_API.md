# ZYD HALO — EDA Execution API & Cross-Window Contract (`EDA_EXECUTION_API.md`)

- **API Version**: `3.1.0-ic01` (extends `3.0.0-eda03` for `INT-02-CR01-R5-R6-R3-IC01`; supersedes `1.0.0` `EDA-01` and `v2` `EDA-02`)
- **Owner**: Window `06_EDA` (branch `agent/eda-03`, sole writer of `engineering/eda/`)
- **Management & Peer Anchors**:
  - Central Management Anchor (`main`): `81b03afa7c0262f8b7ad2db6edc483978b0614c8` (prior R3 anchor `f5246ac7ec02c99c6141a1f518358347410feaa0`)
  - R2 Hardware Anchor: `366076e02ee057fcca0ee8e22cde7943366c8b95` (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`, `3,358,738 B`, SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)
  - IC01 Peer Contract Anchors (read-only): `01_QA=90aae2d8` (`agent/qa-02`, PR `#11`)｜`04_ME=6b171f40` (`agent/me-02`, PR `#9`)｜`05_SCM=b3b7db67` (`agent/scm-02`, PR `#8`)｜`00_MASTER=79af0b68` (`agent/master-r5-r6-r3`, PR `#14`, `ECO_STAGED_NOT_SNAP1`)
- **Target Consumers**:
  - **`01_QA` (`QA-02`)**: Independent IC01-1 admission of `halo_patch_engine_v3.py` (`v3.1.0-ic01`) & Phase D/E independent patch/byte acceptance (`06_EDA` NEVER self-signs `QA_ADMISSION.json`: `qa_admission_self_signed = false`).
  - **`00_MASTER`**: Sole writer of formal hardware candidates (`SNAP-0`, `SNAP-1`, `SNAP-1.rN`, `FINAL`).
  - **`04_ME` & `05_SCM`**: Dynamic `MECHANICAL_INTERFACE.json` v2.0 keepouts & `pcb_process_matrix_r3.json` (`JLC06081H`) process locks.
- **Governance Status**: `CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`

---

## 1. Exit Codes & Canonical Verification Statuses (Aligned with `01_QA` `v2.0.0`)

| Status | Exit Code | Meaning |
| :--- | :---: | :--- |
| `PASS` | `0` | All 10 canonical manifest hashes, `--schematic-parity`, and 8 zero-regression normalized gates executed and passed. |
| `FAIL` | `1` | Target SHA/manifest mismatch, short/DRC error/warning/exclusion regression (including ID swaps), unconnected regression, unauthorized copper/via/zone/whitelist/keepout/footprint/netlist mutation, forbidden `008004`, or strict SI/PI/process violation. Output path remains untouched. |
| `NOT_RUN` | `2` | `--dry-run` preflight completed without writing output, or dependent stage awaiting upstream artifact (`WAIT_<artifact>`). |
| `BLOCKED` | `3` | Native `kicad-cli` missing, matching `.kicad_sch` / libraries missing so `--schematic-parity` cannot execute, or subprocess timeout. Plain DRC **never** substitutes for `--schematic-parity`. |
| *(CLI error)* | `10` | Missing required CLI arguments (e.g., missing `--out` when `--dry-run` is not set). |

---

## 2. Validated Runtime & Toolchain Lock

| Component | Runtime & Binary | Version | Mandatory Operational Rule |
| :--- | :--- | :---: | :--- |
| **Primary Read/Write & DRC/ERC Engine** | WSL2 Ubuntu 24.04 `/usr/bin/python3` (`pcbnew`) + `/usr/bin/kicad-cli` | `9.0.9` | **Sole write engine**. Saves KiCad 9 `(version 20241229)`. Restores exact `.kicad_pro` & `.kicad_dru` bytes after `pcbnew.SaveBoard()`. Safe track/via removal uses `board.Delete(item)` (never corrupting SWIG `Tracks()` iterator via `Remove()`). |
| **Zone Refill & Locked KiCad 9 CLI Flags** | `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` + dynamic `kicad-cli pcb drc --help` probe | `9.0.9` | Verified KiCad 9.0.9 supported flags: `--format`, `--all-track-errors`, `--schematic-parity`, `--severity-all`, `--severity-exclusions`, `--exit-code-violations` (**no `--refill-zones`** on KiCad 9). Engine executes controlled `ZONE_FILLER` on an isolated copy and logs both `pre_refill_sha256` and `post_refill_sha256`. |
| **Auxiliary Cross-Verifier (Read-Only)** | Windows `D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin\kicad-cli.exe` | `10.0.7` | **Strictly isolated copy read-only (`--refill-zones`, never `--save-board`)**. Never saved back to KiCad 9 files. |
| **Signal-Only Autorouter Helper** | `parisxmas/fastroute` CLI | `v0.1.16` | Invoked only on **non-plane signal nets** (`PLANE_IGNORE` enforced on `GND/VSYS/VBUS_5V/V5_POGO_L`) behind per-net all-or-nothing native DRC/warning rollback. |

---

## 3. Hardened Atomic Patch Engine (`halo_patch_engine_v3.py` `v3.1.0-ic01`)

### 3.1 IC01-1 Pre-Admission Self-Verification Suite (Handoff to `01_QA`)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py
```

Executes **13 deterministic native KiCad 9.0.9 positive & adversarial fault-injection tests** covering:
- `T1..T6`: `--pcb`/`--target` CLI parity & `--dry-run`, positive atomic apply with pre/post refill SHA & normalized diff, tampered `.kicad_pcb`/`.kicad_sch`/`.kicad_dru` SHA rejection, missing `.kicad_sch` -> `BLOCKED rc=3`.
- `T7..T10`: Injected DRC error/short rollback, injected `track_dangling` warning rollback, unauthorized rip-up & blind/buried via rejection, and **signed rip-up causing unconnected regression (`GATE4_UNCONNECTED_REGRESSION`) atomic rollback**.
- `T11..T13`: Independent `verify` detection of footprint move, pad-net tampering & forbidden `008004` passive (`GATE6/7/8`), **bit-for-bit `01_QA` canonical `netlist_sha256` alignment (`PCB1 = 3e478a9e3cc01282dd0c26bb3d659804edc4d2c05ea83f463298d40889b76691`)** + `--whitelist-nets` enforcement (`GATE5`), and strict SI/PI thin-power daisy-chain (`--strict-sipi`) + `05_SCM` via-in-pad / `0.40 mm` ring guard (`--enforce-process-rules`).
- Writes `engineering/eda/EDA-03/evidence/phase_a_patch_engine_v3_qa_admission.json` (`qa_admission_self_signed = false`, awaiting `01_QA` independent `QA_ADMISSION.json`).

### 3.2 Patch Export, Atomic Apply & Read-Only Verify CLI (For `00_MASTER` & `01_QA`)

Both `engineering/eda/EDA-03/tools/halo_patch_engine_v3.py` and backward-compatible `engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py` expose identical CLI flags (**zero `--skip-sha` flags exist**):

```bash
# 1. Export manifest-locked v3 patch with 01_QA bit-for-bit 10-field `qa_admission_target_hashes`
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py export \
  --base <BASE.kicad_pcb> \
  --after <CANDIDATE.kicad_pcb> \
  --out <PATCH_V3.json> \
  --name <PATCH_ID> \
  [--whitelist <00_APPROVED_WHITELIST.json>] \
  [--process-manifest <sourcing/data/pcb_process_matrix_r3.json>] \
  [--lib-root <01_hardware_kicad_dir>]

# 2. Dry-run preflight (--pcb or --target; no --out needed; returns rc=2 NOT_RUN if valid)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --pcb <TARGET.kicad_pcb> \
  --patch <PATCH_V3.json> \
  [--lib-root <01_hardware_kicad_dir>] \
  --dry-run

# 3. Atomic 8-gate apply + normalized diff + SI/PI & process audit + per-net ledger
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> \
  --patch <PATCH_V3.json> \
  --out <OUT_VERIFIED.kicad_pcb> \
  --report <AUDIT_LEDGER.json> \
  [--locked-nets "GND,VSYS,VBAT_SW_RB"] \
  [--whitelist-nets "USB_DP,USB_DM,RF_50OHM"] \
  [--process-manifest <sourcing/data/pcb_process_matrix_r3.json> --process-tier R3_DEFAULT_6L_TH_STD] \
  [--strict-sipi] [--enforce-process-rules] \
  [--lib-root <01_hardware_kicad_dir>]

# 4. Read-only 8-gate independent candidate verification (zero writes)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py verify \
  --base <BASE.kicad_pcb> \
  --candidate <CANDIDATE.kicad_pcb> \
  [--strict-sipi] [--enforce-process-rules] \
  [--lib-root <01_hardware_kicad_dir>]
```

### 3.3 Mandatory 8-Gate Atomic Rollback Specification (`01_QA` Aligned)

All mutations execute in an isolated temporary directory preserving `${KIPRJMOD}/../footprints` & `../symbols`. Output is promoted via `os.replace` **only** if all preflight locks and all 8 post-refill gates pass:

1. **10-Field Canonical Manifest Lock (Preflight — bit-for-bit aligned with `01_QA` `compute_target_bundle_hashes`)**: `pcb_sha256`, `sch_sha256`, `netlist_sha256`, `dru_sha256`, `pro_sha256`, `fp_lib_table_sha256`, `sym_lib_table_sha256`, `footprints_tree_sha256`, `symbols_tree_sha256`, `process_manifest_sha256`, plus `pad_net_map_sha256` & `process_stackup_manifest`.
2. **Gate 1 — Zero Shorts**: `cand_shorts == 0` and `new_short_instances == 0`.
3. **Gate 2 — Zero New DRC Rule Errors (Normalized IDs)**: `cand_rule_errors <= base_rule_errors` and `new_rule_error_instances == 0` (blocks error swaps).
4. **Gate 3 & 3B — Zero New Warnings & Zero Hidden Exclusions (Normalized IDs)**: `new_warning_instances == 0` (blocks warning swaps) and `new_exclusion_instances == 0` (`--severity-exclusions`).
5. **Gate 4 — Zero Unconnected Regression**: `cand_unconnected <= base_unconnected`.
6. **Gate 5 — Zero Unauthorized Copper Mutation & Whitelist Lock**: protects legacy tracks, vias, **and copper zones**; enforces signed `authorized_ripup_whitelist`, `--locked-nets`, and `--whitelist-nets`.
7. **Gate 6 — Zero Footprint, Keepout, or Rule Drift**: verifies footprint `(layer, x, y, rot, value, fpid)`, keepout/rule-area zones, `.kicad_pro`, and `.kicad_dru` unchanged.
8. **Gate 7 — Zero Netlist / Schematic Parity Drift**: `new_parity_instances == 0`, `pad_net_map_sha256` unchanged, and `qa_canonical_netlist_sha256` unchanged (works seamlessly on both `199`-conflict R2 and `0`-conflict R3 ECO / `SNAP-1`).
9. **Gate 8 — Forbidden Passive (`008004`), Anti-Thin-Power & Process Via Guard**: hard-blocks any `008004` passive; audits `<0.25 mm` power tracks, `<0.16 mm` thin daisy-chaining (`--strict-sipi`), and `05_SCM` via-in-pad / `0.40 mm` annular ring rules (`--enforce-process-rules`).

---

## 4. SI/PI-Disciplined `JLC06081H` Router & Auditor (`halo_v3_sipi_router.py` `v3.1.0-ic01`)

Ready for IC01-3 execution strictly upon `00_MASTER` formal publication of `SNAP-1`:

```bash
python3 engineering/eda/EDA-03/tools/halo_v3_sipi_router.py \
  --board-key <PCB1|PCB2|PCB3> \
  --pcb <SNAP1_BOARD.kicad_pcb> \
  --out <CANDIDATE_OUT.kicad_pcb> \
  --workdir <ISOLATED_WORKDIR> \
  --mech-spec <mechanical/MECHANICAL_INTERFACE.json> \
  --process-manifest <sourcing/data/pcb_process_matrix_r3.json> \
  --process-tier R3_DEFAULT_6L_TH_STD \
  --in2-mode signal \
  [--whitelist <00_SIGNED_WHITELIST.json>] \
  [--lib-root <01_hardware_kicad_dir>]
```

- **Dynamic `04_ME` v2.0 Keepouts**: parses `ANT1` 6L RF window, `DN_PCB1/2/3_1` top-edge datum notches, `0.35 mm` top/bottom clamping-rail edge margin, `PCB3` `ECO-ME-02` USB-C mid-mount U-slot (`x=4.80..13.90, y=2.75..7.40`), and live-anchored `MK1`/`MK2` `Φ0.90 mm` NPTH (`x-0.75`) + `Φ2.20 mm` `B.Cu` acoustic gasket keepouts.
- **Dynamic `05_SCM` `JLC06081H` Stackup**: `F.Cu (Sig1)` / `In1.Cu (GND2)` / `In2.Cu (Sig3 — signal primary by default, optional local VBUS island)` / `In3.Cu (PWR4 — VSYS)` / `In4.Cu (GND5)` / `B.Cu (Sig6)`; zero blind outer pours, zero thin power daisy-chaining, default `R3_DEFAULT_6L_TH_STD` (`0.40/0.20 mm`, `via_in_pad_allowed=false`).

---

## 5. `SNAP-1` / `SNAP-1.rN` Handoff & Invalidation Protocol

1. **No Unverified Baseline Substitution**: Neither `EDA-02` (`107` unconn) nor `00_MASTER` `ECO_STAGED` (`312` unconn) is treated as a verified `SNAP-1` routing baseline; formal `EDA-03` patches are generated **only** after `00_MASTER` formally publishes `SNAP-1` (`contracts/BASELINE_LOCK.json` + `contracts/HARDWARE_INTERFACE.json`) AND `01_QA` signs `QA_ADMISSION.json`.
2. **`EDA-02` Deprecation Notice**: Byte-level audit (`IC01_PLANE_STRATEGY_AND_MINIMAL_WHITELIST.md`) confirmed `EDA-02` historical patches contain thin `<0.16 mm` `GND/VSYS` daisy-chaining and outer `F/B` blind pours; `06_EDA` recommends NOT carrying those segments into `SNAP-1`.
3. **Automatic `SNAP-1.rN` Invalidation**: Any post-`SNAP-1` ECO rev automatically fails prior patch preflight with `TARGET_PCB_SHA256_MISMATCH` (`rc=1`), forcing clean recomputation on the exact new bytes.
