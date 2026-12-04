# ZYD HALO — EDA Execution API & Cross-Window Contract (`EDA_EXECUTION_API.md`)

- **API Version**: `3.0.0-eda03` (supersedes `1.0.0` from `EDA-01` `085ed463` and `v2` notes in `EDA-02` `984155ea`)
- **Owner**: Window `06_EDA` (branch `agent/eda-03`, sole writer of `engineering/eda/`)
- **Management & Engineering Anchors**:
  - Management Anchor: `f5246ac7ec02c99c6141a1f518358347410feaa0`
  - R2 Hardware Anchor: `366076e02ee057fcca0ee8e22cde7943366c8b95` (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`, `3,358,738 B`, SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)
  - Read-Only Domain References: `QA=8b83bda3`｜`FW=d1ba1449`｜`SW=d53a5c2c`｜`ME=81c947e3`｜`SCM=0bb61a03`｜`EDA-01=085ed463`｜`EDA-02=984155ea`
- **Target Consumers**:
  - **`01_QA` (`QA-02`)**: Phase A independent admission of hardened patch engine (`halo_patch_engine_v3.py`) & Phase D/E independent patch/byte acceptance.
  - **`00_MASTER`**: Sole writer of formal hardware candidates (`SNAP-0`, `SNAP-1`, `SNAP-1.rN`, `FINAL`).
  - **`04_ME` & `05_SCM`**: Mechanical keepouts/Z-envelopes & through-via / HDI process capability inputs.
- **Governance Status**: `CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`

---

## 1. Exit Codes & Canonical Verification Statuses (Aligned with `01_QA` `v1.0.0`)

| Status | Exit Code | Meaning |
| :--- | :---: | :--- |
| `PASS` | `0` | All manifest hashes, `--schematic-parity`, and 7 zero-regression gates executed and passed. |
| `FAIL` | `1` | Target SHA/manifest mismatch, DRC error/short/warning regression, unconnected regression, unauthorized copper/via/rule/netlist mutation, or SI/PI failure. Target/output remains untouched. |
| `NOT_RUN` | `2` | `--dry-run` preflight completed without writing output, or dependent stage awaiting upstream artifact (`WAIT_<artifact>`). |
| `BLOCKED` | `3` | Native `kicad-cli` missing, matching `.kicad_sch` / libraries missing so `--schematic-parity` cannot execute, or subprocess timeout. Plain DRC **never** substitutes for `--schematic-parity`. |
| *(CLI error)* | `10` | Missing required CLI arguments (e.g. missing `--out` when `--dry-run` is not set). |

---

## 2. Validated Runtime & Toolchain Lock

| Component | Runtime & Binary | Version | Mandatory Operational Rule |
| :--- | :--- | :---: | :--- |
| **Primary Read/Write & DRC/ERC Engine** | WSL2 Ubuntu 24.04 `/usr/bin/python3` (`pcbnew`) + `/usr/bin/kicad-cli` | `9.0.9` | **Sole write engine**. Saves KiCad 9 `(version 20241229)`. Restores exact `.kicad_pro` & `.kicad_dru` bytes after `pcbnew.SaveBoard()`. |
| **Zone Refill Flow (KiCad 9)** | `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` | `9.0.9` | KiCad 9 `kicad-cli pcb drc --help` does **not** have `--refill-zones`; engine dynamically checks `--help`, executes controlled `ZONE_FILLER` on an isolated staged copy, and logs **both `pre_refill_sha256` and `post_refill_sha256`**. |
| **Auxiliary Cross-Verifier (Read-Only)** | Windows `D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin\kicad-cli.exe` | `10.0.7` | **Strictly isolated copy read-only (`--refill-zones`)**. Never saved back to KiCad 9 engineering files (`version 20260206` breaks KiCad 9). |
| **Signal-Only Autorouter Helper** | `parisxmas/fastroute` CLI | `v0.1.16` | Invoked as external subprocess on **non-plane signal nets only** (`PLANE_IGNORE` enforced on `GND/VSYS/VBUS_5V`), gated behind per-net all-or-nothing native DRC/warning rollback. |

---

## 3. Hardened Atomic Patch Engine (`halo_patch_engine_v3.py`)

### 3.1 Phase A Independent Admission Entrypoint (For `01_QA`)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py
```

Executes **9 deterministic native KiCad 9.0.9 positive & adversarial tests** (valid apply, `--pcb`/`--target` CLI parity, tampered `.kicad_pcb` SHA, tampered `.kicad_sch` SHA, missing `.kicad_sch` -> `BLOCKED rc=3`, tampered `.kicad_dru`, injected DRC error/short rollback, injected `track_dangling` warning rollback, unauthorized legacy rip-up & unauthorized blind/buried via rejection) and writes `engineering/eda/EDA-03/evidence/phase_a_patch_engine_v3_qa_admission.json`.

### 3.2 Patch Export & Atomic Apply CLI (For `00_MASTER` & `01_QA`)

Both `engineering/eda/EDA-03/tools/halo_patch_engine_v3.py` and the backward-compatible wrapper `engineering/eda/EDA-02/scripts/apply_halo_v2_patch.py` share identical CLI flags (`--target` and `--pcb` are interchangeable aliases; `--out` is optional under `--dry-run`; **zero `--skip-sha` flags exist**):

```bash
# 1. Export manifest-locked v3 patch (refuses export if any legacy copper changed outside --whitelist)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py export \
  --base <BASE.kicad_pcb> \
  --after <CANDIDATE.kicad_pcb> \
  --out <PATCH_V3.json> \
  --name <PATCH_ID> \
  [--whitelist <00_APPROVED_WHITELIST.json>] \
  [--lib-root <01_hardware_kicad_dir>]

# 2. Dry-run preflight (--pcb or --target; no --out needed; returns rc=2 NOT_RUN if manifest valid)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --pcb <TARGET.kicad_pcb> \
  --patch <PATCH_V3.json> \
  [--lib-root <01_hardware_kicad_dir>] \
  --dry-run

# 3. Atomic 7-gate apply + full SHA & per-net ledger report
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> \
  --patch <PATCH_V3.json> \
  --out <OUT_VERIFIED.kicad_pcb> \
  --report <AUDIT_LEDGER.json> \
  [--nets "USB_DP,USB_DM,RF_50OHM,RF_ANT"] \
  [--lib-root <01_hardware_kicad_dir>]
```

### 3.3 Mandatory 7-Gate Atomic Rollback Specification

All mutations execute in an isolated temporary directory staging `kicad_project/` alongside `../footprints/` and `../symbols/` (preserving exact R2 `124`-warning library resolution). Output is written via `os.replace` **only** if all preflight locks and all 7 post-refill gates pass:

1. **Manifest & SHA Lock (Preflight)**: Exact SHA-256 match on `.kicad_pcb`, `.kicad_sch`, `.kicad_pro`, `.kicad_dru`, `fp-lib-table`, `sym-lib-table`, `footprints/` & `symbols/` tree digests, `pad_net_map_sha256`, and `process_stackup_manifest` (rejects blind/buried/microvias unless `allow_blind_buried_vias` / `allow_microvias` is `true` in `.kicad_pro`).
2. **Gate 1 — Zero Shorts**: `shorts_after == 0`.
3. **Gate 2 — Zero New DRC Errors**: `errors_after <= errors_before`.
4. **Gate 3 — Zero New DRC Warnings**: `warnings_after <= warnings_before` **and** per-type warning count never increases.
5. **Gate 4 — Zero Unconnected Regression**: `unconnected_after <= unconnected_before`.
6. **Gate 5 — Zero Unauthorized Copper Mutation**: `unauthorized_copper_mutated_count == 0` (legacy tracks/vias may only be removed if explicitly listed in a signed `authorized_ripup_whitelist` with a valid `approval_id`).
7. **Gate 6 & Gate 7 — Zero Rule, Footprint, or Netlist Parity Drift**: `.kicad_pro` & `.kicad_dru` SHA-256 unchanged, `0` footprints moved/deleted, `pad_net_map_sha256` unchanged, and `0` new `--schematic-parity` conflicts.

---

## 4. SI/PI-Disciplined Priority Router & Auditor (`halo_v3_sipi_router.py`)

Used in Phase A/B isolated experiments and ready for Phase C `SNAP-1` execution:

```bash
python3 engineering/eda/EDA-03/tools/halo_v3_sipi_router.py \
  --board-key <PCB1|PCB2> \
  --pcb <SNAP1_BOARD.kicad_pcb> \
  --out <CANDIDATE_OUT.kicad_pcb> \
  --workdir <ISOLATED_WORKDIR> \
  [--whitelist <00_APPROVED_WHITELIST.json>] \
  [--lib-root <01_hardware_kicad_dir>]
```

### Engineering Rules Enforced Over `v2`:
- **Stackup-Disciplined Reference & Power Planes (No Blind 6L Full Pours)**: `In1.Cu` (`GND` top return), `In4.Cu` (`GND` bottom return), `In3.Cu` (`VSYS` power plane), `In2.Cu` (`VBUS_5V` plane); zero indiscriminate full-board `F.Cu`/`B.Cu` pours; enforces ME-01 `ANT1` 6L RF window, `DN_PCB1_1` notch, and `MK1`/`MK2` `B.Cu` acoustic gasket keepouts.
- **No Thin Signal-Wire Power/Ground Daisy-Chaining**: `GND`, `VSYS`, `VBUS_5V`, `V5_POGO_L` are strictly excluded from thin signal routing (`PLANE_IGNORE` + `exclude_nets`), connecting only via compliant inner planes + short `>=0.18 mm` stubs + `0.35/0.20 mm` through-vias.
- **Priority Net-Transactional Order**: `P0` Planes/Stitching → `P1` `USB_DP/DM`, `XTAL_P/N`, `RF_50OHM/RF_ANT` → `P2` Transactional `FastRoute` signals → `P3` `HALO` 6L continuous-geometry A* signals + dangling cleanup.
- **Mandatory SI/PI & Blocker Audit (`sipi_return_current_audit.py`)**: Reports honest `PASS / FAIL_OPEN_BLOCKERS` across plane discipline, sheet-resistance IR drop, `USB/XTAL` skew & connectivity, `RF` return via proximity, and geometric blocker coordinates (`DRC 0 errors != SI/PI PASS`).

---

## 5. `SNAP-0` Historical Migration vs `SNAP-1` / `SNAP-1.rN` Handoff Protocol

1. **Phase A `SNAP-0` Historical Migration Only (`engineering/eda/EDA-03/candidates_snap0_historical_migration/`)**:
   - Contains manifest-locked `v3` historical migration patches for `PCB1` (`d43736d9...`), `PCB2 Variant A` (`7bb422ea...`), and rebuilt `PCB2 Variant B` (`f2d4b2dc...`). Whichever truth `00` + `01` sign in `contracts/BASELINE_LOCK.json`, `01` admits and `00` applies the matching SHA-bound patch without bypassing SHA. **Note**: Formal `EDA-03` patches are **not** submitted on `SNAP-0`.
2. **Phase C `SNAP-1` & `SNAP-1.rN` Invalidation Rule**:
   - `06_EDA` generates formal `EDA-03` routing patches **only** after receiving `00`'s `SNAP-1` (`contracts/BASELINE_LOCK.json` + `contracts/HARDWARE_INTERFACE.json`) and approved via/whitelist rules.
   - If `00` publishes `SNAP-1.rN`, `halo_patch_engine_v3.py` automatically rejects any prior `SNAP-1` patch via `TARGET_PCB_SHA256_MISMATCH` (`rc=1`), and `06_EDA` recomputes only affected nets on `SNAP-1.rN`.

---

## 6. Legacy `EDA-01` Toolkit Compatibility

Existing `engineering/eda/tools/halo_eda_exec.py` (`probe`, `inspect`, `check-mech`, `place`, `route-region`, `check-drc`, `edit-sch`) and `engineering/eda/tools/router_6l_hdi.py` (fixed in `EDA-03` so `keepouts=None` no longer bleeds PCB1 keepouts onto PCB2) remain 100% callable for `00_MASTER` local placement/ECO tasks.
