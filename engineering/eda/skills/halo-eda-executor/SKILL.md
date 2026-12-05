---
name: halo-eda-executor
description: "ZYD HALO 6-layer JLC06081H KiCad 9.0.9 headless EDA execution skill (v3.1.1). Provides unconditional external target-manifest binding (P0-01), independent 00_MASTER external rip-up authorization + trusted-baseline verification (P0-02), KiCad 9 SWIG-safe atomic 8-gate patch export/apply/verify with per-net unconnected regression & structural invariants (halo_patch_engine_v3.py), and dynamic 04_ME v2.0 + 05_SCM JLC06081H SI/PI-disciplined 6L routing (halo_v3_sipi_router.py)."
license: MIT
metadata:
  author: ZYD HALO 06_EDA (branch agent/eda-03)
  version: "3.1.1"
  primary_engine: "KiCad 9.0.9 Native (WSL2 Ubuntu 24.04 pcbnew + kicad-cli)"
---

# HALO EDA Executor Skill (`v3.1.1`)

Deterministic, externally manifest-locked, SI/PI-disciplined 6-layer KiCad 9.0.9 execution layer for ZYD HALO (`PCB1_Right_Main`, `PCB2_Left_Sub_30mm`, `PCB3_Right_Tail_USBC`).

## Non-Negotiable IC01-R1 Security & Execution Invariants

1. **P0-01 Unconditional External Target Hash Manifest (`--target-manifest`)**:
   - Every formal `apply` (and all 5 locked CLIs in `engineering/eda/`) unconditionally requires an external `halo_target_manifest_v1` JSON separate from `--patch`. Missing, empty, incomplete, invalid-SHA, or version-mismatched manifests reject BEFORE any write with zero target/output byte drift.
   - Binds `.kicad_pcb`, `.kicad_sch`, `.kicad_pro`, `.kicad_dru`, `pad_net_map_sha256`, `01_QA`-identical `qa_canonical_netlist_sha256`, `fp-lib-table`, `footprints/`, `sym-lib-table`, `symbols/`, `footprint_count`, and `process_stackup_manifest`. Missing `.kicad_sch` returns explicit `BLOCKED` (`rc=3`).
2. **P0-02 Independent External MASTER Rip-Up Authorization (`--auth-manifest` + `--trusted-baseline`)**:
   - Patch-internal `approval_id` is **NEVER** trusted as authorization.
   - Any legacy track/via/arc removal requires BOTH an external `00_MASTER` `--auth-manifest` (`halo_master_ripup_authorization_v1`) AND an independent `--trusted-baseline` (`halo_master_trusted_baseline_v1`) pinning `auth_manifest_sha256`, `approval_id`, `snapshot_version`, `expires_utc`, `allowed_operations`, `allowed_nets`, and exact live KiCad UUID (`object_id`) + geometry.
   - Executor NEVER generates or self-signs authorization manifests. Copper zone deletion is unconditionally forbidden.
3. **KiCad 9.0.9 Write Lock, SWIG-Safe Removal & 8-Gate Atomic Rollback (`qa_admission_self_signed = false`)**:
   - All writes run in WSL2 KiCad `9.0.9` using `board.Delete(item)` (never `Remove()`), controlled `pcbnew.ZONE_FILLER` refill logging pre/post refill SHA-256, and `kicad-cli pcb drc --schematic-parity --severity-all --severity-exclusions --all-track-errors`.
   - Rolls back atomically (`rc=1`, target & sentinel output bytes untouched) on any short, new normalized error/warning/exclusion ID, total OR **per-net** unconnected regression (`GATE4_PER_NET_UNCONNECTED_REGRESSION`), unauthorized track/via/arc/zone/whitelist mutation, footprint/keepout/copper-layer/rule drift, netlist/parity drift, `008004` passive, blind outer `F.Cu`/`B.Cu` full pour, thin power daisy-chain (`<0.16 mm`), or `05_SCM` via-in-pad / `0.40 mm` ring violation.
4. **Governance Discipline**:
   - `06_EDA` NEVER self-signs `01_QA` admission (`qa_admission_self_signed = false`).
   - NEVER run formal PCB routing before `01_QA` passes `v3.1.1` AND `00_MASTER` publishes `SNAP-1`.

## Key Entrypoints

```bash
# 1. Native KiCad 9.0.9 22-Case Regression & CLI Security Suite (T1..T22)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. Freeze External Target Hash Manifest (read-only)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py freeze-manifest \
  --target <TARGET.kicad_pcb> --out <TARGET_MANIFEST.json> --snapshot-version <SNAP-1>

# 3. Formal Manifest-Locked Atomic Apply (add --auth-manifest + --trusted-baseline only when ripping up)
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py apply \
  --target <TARGET.kicad_pcb> --patch <PATCH_V3.json> \
  --target-manifest <MASTER_TARGET_MANIFEST.json> \
  [--auth-manifest <MASTER_RIPUP_AUTH.json> --trusted-baseline <MASTER_TRUSTED_BASELINE.json>] \
  --out <OUT.kicad_pcb> --report <LEDGER.json> --strict-sipi --enforce-process-rules

# 4. Read-Only 8-Gate Independent Verification
python3 engineering/eda/EDA-03/tools/halo_patch_engine_v3.py verify \
  --base <BASE.kicad_pcb> --candidate <CANDIDATE.kicad_pcb>
```

Full contracts: `engineering/eda/EDA_EXECUTION_API.md` & `engineering/eda/EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md`.
