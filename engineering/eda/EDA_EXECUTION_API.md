# ZYD HALO — EDA Execution API & Cross-Window Contract (`EDA_EXECUTION_API.md`)

- **API Version**: `3.2.2` (`IC01-R1-E-06` Targeted Security Closure of `V321-API-01` & `V321-FS-01` + `V321-DEPLOY-01` minimal deployment handoff; supersedes `3.2.1`)
- **Owner**: Window `06_EDA` (branch `agent/eda-03`, Open PR `#13`, sole writer of `engineering/eda/`)
- **Management & Peer Anchors**:
  - Central Management Anchor (`main`): `5ba2975f2ce7a23ca57baec05c5874e94a4ec3fd` (`research/INT-02/CR01-R5-R6-R3/IC01-R1-D-VERIFY/CENTRAL_REVIEW.md`)
  - `01_QA` Independent Security Audit Anchor: `47e51214bded746686ca99fea149daf475e7f7f5` (`IC01_R1D_M03_EDA_V321_SECURITY_AUDIT.json`, `IC01_R1D_UNIFIED_DEFECT_MATRIX.json`)
  - Prior `06_EDA` Input HEAD (`v3.2.1`): `559e12ecc35332fe2aa43de611537e917a9f1519`
- **Four-Axis Governance Status**:
  - **`CODE_STATUS`**: `PASS` (`V321-API-01`, `V321-FS-01`, and all prior R1-B/C/D code defects closed in candidate `v3.2.2`; `qa_admission_self_signed = false`)
  - **`ISOLATED_TEST_STATUS`**: `PASS` (`54/54` native tests across WSL2 ext4 + WSL2 DrvFs `9p` + Native Windows NTFS)
  - **`DEPLOYMENT_STATUS`**: **`BLOCKED`** (`V321-DEPLOY-01` — independent production trust root `/etc/zyd-halo/trust_root/master_trust_root.json` and OS UID/RO-mount isolation not deployed; production mode fails closed `rc=3`)
  - **`QA_ADMISSION_STATUS`**: **`BLOCKED`** (cannot transition to `PASS` while production trust root is undeployed and pending independent `01_QA` re-verification; formal PCB routing strictly prohibited)

---

## 1. Exit Codes (`v3.2.2`)

| Status | Exit Code | Meaning |
| :--- | :---: | :--- |
| `PASS` | `0` | Pinned Ed25519 trust root verified, signed `--target-manifest`/`--auth-manifest`/`--trusted-baseline` verified, anti-replay passed, KiCad 9.0.9 DRC/ERC/parity & 8 gates passed, multi-file WAL atomic commit verified, nonce recorded. |
| `FAIL` | `1` | Unsigned/tampered/unknown/revoked Ed25519 signature, env/root substitution, replay detected, expiry/scope/object mismatch, protected formal/worktree/aux-artifact path (including mixed-case on Windows NTFS & WSL2 DrvFs and case-insensitive protected basenames on all OSes), DRC/ERC/parity/per-net/structural gate failure, disabled legacy entrypoint, or mid-commit rollback. Target & sentinel files **100% unchanged**. |
| `NOT_RUN` | `2` | `--dry-run` preflight succeeded (zero disk writes, zero nonce consumed) OR argparse rejected omitted mandatory flags / removed `--no-rollback` / `--no-drc`. |
| `BLOCKED` | `3` | Production trust root undeployed/writable/unsupported-FS (`PRODUCTION_TRUST_ROOT_UNDEPLOYED` / `PRODUCTION_TRUST_ROOT_UNSUPPORTED_FS`), missing `.kicad_sch` (`MISSING_SCHEMATIC_PARITY_BLOCKED`), or missing `kicad-cli`. |
| *(CLI error)* | `10` | Missing `--out` when `--dry-run` is not set. |

---

## 2. Core `v3.2.2` Modules & Unified Entrypoint Contract

1. **`engineering/eda/EDA-03/tools/halo_trust_core.py`** (`v3.2.2`):
   - Verify-only Ed25519 trust root loader (ZERO private keys/signing in runtime), domain-separated verification (`ZYD-HALO-V320-{TARGET-MANIFEST,AUTH-GRANT,TRUSTED-BASELINE}-V1`), `ReplayLedger` (`fcntl.flock`), scoped `AtomicMultiFileTransaction` (`dir_fd` + `O_NOFOLLOW` + inode pinning + backup-SHA crash recovery), and unforgeable/revocable `open_verified_stage_context()`.
   - **`V321-FS-01` Cross-Filesystem Guard**:
     - `validate_auxiliary_output_path()` blocks `PROTECTED_AUX_BASENAMES` (`BASELINE_LOCK.json`, `MASTER_TRUST_ROOT.json`, `SHA256SUMS.txt`, `QA_ADMISSION.json`, `IC01_R1D_QA_ADMISSION.json`, etc.) **case-insensitively on all filesystems**.
     - `is_path_on_case_insensitive_fs()` uses real OS/filesystem semantics (`os.name == "nt"` on Windows NTFS; direct `st_dev`-scoped `os.path.samefile()` case-flip probe + `/proc/mounts` fstype/options for `9p`+`drvfs`/`ntfs`/`vfat`/`cifs`/`exfat` on Linux/WSL2) — enforcing case-folded formal path & worktree containment on Windows NTFS and WSL2 DrvFs while preserving legitimate case-sensitive paths on POSIX `ext4`.
2. **`engineering/eda/EDA-02/scripts/halo_v2_hybrid_router.py`** (`V321-API-01` hardened in `v3.2.2`):
   - `main()` and `run_halo_v2_hybrid()` remain permanently disabled (`rc=1` / `PermissionError`).
   - **`add_board_aware_inner_planes_and_stitch()`**: **PERMANENTLY DISABLED** (`raise PermissionError("LEGACY_DIRECT_PCB_WRITE_DISABLED: ...")`, 0 active callers in repo).
   - **`prune_violating_new_copper(..., stage_tx_ctx=None)`** and **`prune_dangling_new_copper(..., stage_tx_ctx=None)`**: **LOCKED** to an active, verified `halo_trust_core.StageTransactionContext` issued by `open_verified_stage_context()` (re-verified at entry AND right before `pcbnew.SaveBoard()`, with sidecars written via `_atomic_write_bytes_no_follow()`). Calling with `None`, forged, revoked, or out-of-stage context raises `PermissionError` with 0-byte target change.
3. **`engineering/eda/EDA-03/tools/halo_v3_sipi_router.py`** (`v3.2.2`):
   - Extends `open_verified_stage_context(workdir / "stage", ...)` across all staging operations and passes `stage_tx_ctx=stage_ctx` into `prune_violating_new_copper()` and `prune_dangling_new_copper()`.
4. **`engineering/eda/EDA-03/tools/halo_patch_engine_v3.py`**, **`halo_unified_mutations.py`**, **`engineering/eda/tools/halo_eda_exec.py`**, **`patch_engine.py`**, **`apply_halo_v2_patch.py`**, **`router_6l_hdi.py`**, **`eda02_harness.py`**, **`mechanical_guard.py`**, **`qa_bridge.py`**:
   - Unified `v3.2.2` governed mutation & guarded auxiliary output pipeline (0 unprotected write entrypoints remaining across all 20 runtime/tool modules).

---

## 3. Native Verification Commands (`KiCad 9.0.9` + Native Windows NTFS)

```bash
# 1. Historical 22-case native KiCad 9.0.9 regression (WSL2 ext4)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. 19-case v3.2.0 adversarial security, entrypoints & multi-file atomic transaction suite (WSL2 ext4)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v320_security_and_entrypoints.py

# 3. 7-case v3.2.1 path, auxiliary output, API capability & recovery suite (WSL2 ext4)
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v321_path_api_and_boundary.py

# 4. 4-case v3.2.2 legacy helper API (V321-API-01) + POSIX ext4 & WSL2 DrvFs 9p (V321-FS-01) suite
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v322_api_and_fs_security.py

# 5. Full one-click WSL2 52-case reproduction, git scope isolation & SHA256SUMS verification
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```

```powershell
# 6. 2-case Native Windows NTFS cross-platform security suite (must run on Windows os.name == 'nt')
$env:PYTHONDONTWRITEBYTECODE='1'; python engineering\eda\EDA-03\tests\test_v322_windows_ntfs_security.py
```

Detailed architecture & deployment handoff specs: [`EDA-03/TRUST_MODEL_AND_BOUNDARY.md`](EDA-03/TRUST_MODEL_AND_BOUNDARY.md), [`EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md`](EDA-03/EXTERNAL_AUTH_MANIFEST_SPEC.md), [`EDA-03/TRUST_ROOT_DEPLOYMENT_GUIDE.md`](EDA-03/TRUST_ROOT_DEPLOYMENT_GUIDE.md), [`EDA-03/PRODUCTION_DEPLOYMENT_HANDOFF.md`](EDA-03/PRODUCTION_DEPLOYMENT_HANDOFF.md), [`EDA-03/QA_INDEPENDENT_ADMISSION_GUIDE.md`](EDA-03/QA_INDEPENDENT_ADMISSION_GUIDE.md).
