# ZYD HALO — EDA Execution API & Cross-Window Contract (`EDA_EXECUTION_API.md`)

- **API Version**: `3.1.1` (`IC01-R1` P0 Security Defect Closure; supersedes `3.1.0-ic01`, `3.0.0-eda03`, `v2` `EDA-02`, and `1.0.0` `EDA-01`)
- **Owner**: Window `06_EDA` (branch `agent/eda-03`, sole writer of `engineering/eda/`)
- **Management & Peer Anchors**:
  - Central Management Anchor (`main`): `72420069cd2ab8ac27e9b2ac2e45d0053932aa71` (`research/INT-02/CR01-R5-R6-R3/IC01/`)
  - `01_QA` Independent Audit Anchor (`agent/qa-02`, PR `#11`): `23f32b1906c1cc6852b3aa209dce26c4e537d36b` (`QA_ADMISSION.json`, `IC01_V3_INDEPENDENT_ADMISSION_AUDIT.json`)
  - Prior `06_EDA` Input HEAD: `6f13e44cc94765f04e1b8fa7be0f8ee1ddecb02e` (`v3.1.0-ic01`)
  - R2 Hardware Anchor: `366076e02ee057fcca0ee8e22cde7943366c8b95` (`ZYD_HALO_INT-02-CR01-R5-R6-R2_MASTER_Package.zip`, `3,358,738 B`, SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df`)
- **Target Consumers**:
  - **`01_QA` (`QA-02`)**: Independent security re-verification & admission of `HALO EDA Executor v3.1.1` (`qa_admission_self_signed = false`; see [`EDA-03/QA_HANDOFF.json`](EDA-03/QA_HANDOFF.json) & [`EDA-03/DEFECT_CLOSURE_MATRIX.json`](EDA-03/DEFECT_CLOSURE_MATRIX.json)).
  - **`00_MASTER`**: Sole writer of formal hardware candidates (`SNAP-1`, `SNAP-1.rN`, `FINAL`) and sole issuer of `halo_master_ripup_authorization_v1` & `halo_master_trusted_baseline_v1`.
  - **`04_ME` & `05_SCM`**: Dynamic `MECHANICAL_INTERFACE.json` v2.0 keepouts & `pcb_process_matrix_r3.json` (`JLC06081H`) process locks.
- **Governance Status**: `WAIT_INPUT / CANDIDATE_PR / NOT_MERGED_TO_MAIN / NOT_FROZEN / NOT_FOR_FAB`

---

## 1. Exit Codes & Canonical Verification Statuses (Aligned with `01_QA`)

| Status | Exit Code | Meaning |
| :--- | :---: | :--- |
| `PASS` | `0` | External `--target-manifest` (P0-01), independent external MASTER `--auth-manifest` + `--trusted-baseline` (when any rip-up is requested, P0-02), `--schematic-parity`, and all 8 zero-regression normalized gates passed. |
| `FAIL` | `1` | Missing/empty/incomplete/invalid-SHA/version-mismatched target manifest, target SHA mismatch, missing/forged/untrusted/expired/out-of-scope/object-mismatched rip-up authorization, short/DRC error/warning/exclusion regression, total OR per-net unconnected regression, unauthorized copper/arc/via/zone/whitelist/keepout/layer/footprint/netlist mutation, forbidden `008004`, or strict SI/PI/process violation. Target PCB & pre-existing output bytes remain **100% unchanged**. |
| `NOT_RUN` | `2` | `--dry-run` preflight succeeded (after passing P0-01 + P0-02 checks) without writing output; or argparse CLI error when mandatory flags (`--target-manifest`) are omitted. |
| `BLOCKED` | `3` | Native `kicad-cli` missing, matching `.kicad_sch` missing so `--schematic-parity` cannot execute, or subprocess failure. Plain DRC **never** substitutes for `--schematic-parity`. |
| *(CLI error)* | `10` | Missing `--out` when `--dry-run` is not set. |

---

## 2. Validated Runtime & Toolchain Lock

| Component | Runtime & Binary | Version | Mandatory Operational Rule |
| :--- | :--- | :---: | :--- |
| **Primary Read/Write & DRC/ERC Engine** | WSL2 Ubuntu 24.04 `/usr/bin/python3` (`pcbnew`) + `/usr/bin/kicad-cli` | `9.0.9` | **Sole write engine**. Saves KiCad 9 `(version 20241229)`. Restores exact `.kicad_pro` & `.kicad_dru` bytes after `pcbnew.SaveBoard()`. Safe track/via/arc removal uses `board.Delete(item)` (fixes KiCad 9 SWIG `Remove()` crash `V3-DEF-01A`). |
| **Zone Refill & Locked KiCad 9 CLI Flags** | `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` + dynamic `kicad-cli pcb drc --help` probe | `9.0.9` | Verified KiCad 9.0.9 supported flags: `--format`, `--all-track-errors`, `--schematic-parity`, `--severity-all`, `--severity-exclusions`, `--exit-code-violations` (**no `--refill-zones`** on KiCad 9). Engine runs controlled `ZONE_FILLER` in an isolated copy and logs both `cand_pre_refill_sha256` and `cand_post_refill_sha256`. |
| **Auxiliary Cross-Verifier (Read-Only)** | Windows `D:\AI-AR眼镜\codex-tools\kicad-10.0.7\bin\kicad-cli.exe` | `10.0.7` | **Strictly isolated copy read-only (`--refill-zones`, never `--save-board`)**. Never saved back to KiCad 9 files. |
| **Signal-Only Autorouter Helper** | `parisxmas/fastroute` CLI | `v0.1.16` | Invoked only on **non-plane signal nets** (`PLANE_IGNORE` enforced on `GND/VSYS/VBUS_5V/V5_POGO_L`) behind per-net atomic rollback. |

---

## 3. Hardened Atomic Patch Engine (`halo_patch_engine_v3.py` `v3.1.1`)

### 3.1 IC01-R1 Security Hardening Summary (`P0-01`, `P0-02`, `V3-DEF-01A/03/04`)

1. **`P0-01 / V3-DEF-02` — Unconditional External Target Hash Manifest (`--target-manifest` / `--manifest`)**:
   - Formal `apply` unconditionally requires an independent external target manifest file (`halo_target_manifest_v1`), separate from `--patch`. Missing, empty, blank, incomplete, non-64-hex SHA, missing `snapshot_version`, version-mismatched, or live-mismatched manifests are rejected **before any write** with zero target/output byte drift.
   - Mandatorily binds `.kicad_pcb`, `.kicad_sch`, `.kicad_pro`, `.kicad_dru`, `pad_net_map_sha256`, `qa_canonical_netlist_sha256` (bit-for-bit aligned with `01_QA`), `fp-lib-table`, `footprints/`, `sym-lib-table`, `symbols/`, `footprint_count`, `process_stackup_manifest`, and internal `qa_admission_target_hashes` parity.
   - All 5 CLI entrypoints (`halo_patch_engine_v3.py`, `apply_halo_v2_patch.py`, `engineering/eda/tools/patch_engine.py`, `engineering/eda/tools/halo_eda_exec.py`, `halo_v3_sipi_router.py`) are locked to `v3.1.1` with `--no-drc` removed (`DRC_BYPASS_PROHIBITED`).
2. **`P0-02 / V3-DEF-01B` — Independent External MASTER Rip-Up Authorization (`--auth-manifest` + `--trusted-baseline`)**:
   - Patch-internal `approval_id` is **NEVER** trusted as authorization.
   - Any legacy copper removal requires BOTH `--auth-manifest` (`halo_master_ripup_authorization_v1`) AND independent `--trusted-baseline` (`halo_master_trusted_baseline_v1`, `owner_window == "00_MASTER"`) pinning `auth_manifest_sha256`, `approval_id`, `approved_by == "00_MASTER"`, `snapshot_version`, `target_pcb_sha256`, and `target_manifest_sha256`.
   - Enforces UTC expiration (`expires_utc`), `allowed_operations`, `allowed_nets`, and exact 1-to-1 live KiCad UUID (`object_id`) + geometry binding. Executor provides **zero** auth-generation or self-signing commands. See full specification in [`EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md`](EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md).
3. **`V3-DEF-01A` / `V3-DEF-03` / `V3-DEF-04`**:
   - KiCad 9 SWIG-safe `board.Delete(item)` verified end-to-end on positive authorized rip-up + re-route + reload (`T19`) and rollback (`T10`, `T20`).
   - 6-bucket normalized DRC fingerprint diff + `--severity-exclusions` + **`GATE4_PER_NET_UNCONNECTED_REGRESSION`** (blocks signal regression even when total board unconnected drops, `T20`).
   - Full structural invariants on `export`/`apply`/`verify`: footprint `(layer, x, y, rot, value, fpid)` + `008004` ban, keepout rule-areas, enabled copper layers, `PCB_ARC`, copper zone deletion guard, and `--strict-sipi` blind outer full-pour guard (`GATE8_BLIND_OUTER_FULL_POUR`, `T21`–`T22`).

### 3.2 Native KiCad 9.0.9 Security & Regression Verification Suite (`22/22 PASS`)

```bash
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py
```

- Reuses all `13/13` baseline tests (`T1..T13`) and adds `9/9` real CLI counterexamples & fault-injection tests (`T14..T22`) across isolated KiCad `9.0.9` copies.
- Writes [`EDA-03/evidence/CLI_SECURITY_TEST_RESULTS.json`](EDA-03/evidence/CLI_SECURITY_TEST_RESULTS.json) and [`EDA-03/evidence/phase_a_patch_engine_v3_qa_admission.json`](EDA-03/evidence/phase_a_patch_engine_v3_qa_admission.json) (`qa_admission_self_signed = false`).

### 3.3 CLI Entrypoints (For `00_MASTER` & `01_QA`)

```bash
# 1. Read-only target hash manifest freeze (no modification to PCB, never signs auth)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py freeze-manifest \
  --target <TARGET.kicad_pcb> \
  --out <TARGET_MANIFEST.json> \
  --snapshot-version <SNAP-1> \
  [--lib-root <01_hardware_kicad_dir>] \
  [--process-manifest <sourcing/data/pcb_process_matrix_r3.json>]

# 2. Export manifest-locked v3 patch (never embeds trusted authorization)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py export \
  --base <BASE.kicad_pcb> \
  --after <CANDIDATE.kicad_pcb> \
  --out <PATCH_V3.json> \
  --name <PATCH_ID> \
  --snapshot-version <SNAP-1> \
  [--auth-manifest <MASTER_RIPUP_AUTH.json>] \
  [--process-manifest <sourcing/data/pcb_process_matrix_r3.json>] \
  [--lib-root <01_hardware_kicad_dir>]

# 3. Formal atomic 8-gate apply (mandatory --target-manifest; --auth-manifest + --trusted-baseline required for any rip-up)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> \
  --patch <PATCH_V3.json> \
  --target-manifest <MASTER_TARGET_MANIFEST.json> \
  [--auth-manifest <MASTER_RIPUP_AUTH.json> --trusted-baseline <MASTER_TRUSTED_BASELINE.json>] \
  --out <OUT_VERIFIED.kicad_pcb> \
  --report <AUDIT_LEDGER.json> \
  [--locked-nets "GND,VSYS,VBAT_SW_RB"] \
  [--whitelist-nets "USB_DP,USB_DM,RF_50OHM"] \
  [--process-manifest <sourcing/data/pcb_process_matrix_r3.json> --process-tier R3_DEFAULT_6L_TH_STD] \
  [--strict-sipi] [--enforce-process-rules] \
  [--lib-root <01_hardware_kicad_dir>] \
  [--dry-run]

# 4. Read-only 8-gate independent candidate verification (zero writes)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py verify \
  --base <BASE.kicad_pcb> \
  --candidate <CANDIDATE.kicad_pcb> \
  [--strict-sipi] [--enforce-process-rules] \
  [--lib-root <01_hardware_kicad_dir>]
```

---

## 4. SI/PI-Disciplined `JLC06081H` Router (`halo_v3_sipi_router.py` `v3.1.1`)

Strictly blocked from formal execution until `01_QA` signs `QA_ADMISSION.json` (`PASS`) AND `00_MASTER` publishes `SNAP-1`:

```bash
python3 engineering/eda/EDA-03/tools/halo_v3_sipi_router.py \
  --board-key <PCB1|PCB2|PCB3> \
  --pcb <SNAP1_BOARD.kicad_pcb> \
  --out <CANDIDATE_OUT.kicad_pcb> \
  --workdir <ISOLATED_WORKDIR> \
  --target-manifest <MASTER_TARGET_MANIFEST.json> \
  --mech-spec <mechanical/MECHANICAL_INTERFACE.json> \
  --process-manifest <sourcing/data/pcb_process_matrix_r3.json> \
  --process-tier R3_DEFAULT_6L_TH_STD \
  --in2-mode signal \
  [--auth-manifest <MASTER_RIPUP_AUTH.json> --trusted-baseline <MASTER_TRUSTED_BASELINE.json>] \
  [--lib-root <01_hardware_kicad_dir>]
```

---

## 5. `SNAP-1` Governance & Zero-Self-Sign Discipline

1. `06_EDA` does **NOT** self-sign `QA_ADMISSION.json` (`qa_admission_self_signed = false`).
2. Formal PCB routing is strictly prohibited until BOTH `01_QA` passes `HALO EDA Executor v3.1.1` AND `00_MASTER` formally publishes `SNAP-1` (`BASELINE_LOCK.json` + signed target manifests).
3. Neither `EDA-02` (`107` unconn) nor `00_MASTER` pre-SNAP staging (`312`/`385` unconn) is treated as a verified `SNAP-1` routing baseline.
