# ZYD HALO｜01_QA 独立验收与复验指南 (`QA_INDEPENDENT_ADMISSION_GUIDE.md`)

- **被测对象**：`HALO EDA Executor v3.2.2`（分支 `agent/eda-03`，Open PR `#13`）
- **整改基线**：相对 `v3.2.1`（`559e12ecc35332fe2aa43de611537e917a9f1519`）、`01_QA` 安全审计（`47e51214bded746686ca99fea149daf475e7f7f5`）及中央验收（`5ba2975f2ce7a23ca57baec05c5874e94a4ec3fd`）
- **当前独立四维状态**：
  - `CODE_STATUS`: `PASS`（`V321-API-01`、`V321-FS-01` 及历史 R1-B/C/D 代码缺陷均已闭环）
  - `ISOLATED_TEST_STATUS`: `PASS`（`54/54`：WSL2 KiCad `9.0.9` `52/52` + Native Windows NTFS `2/2`）
  - `DEPLOYMENT_STATUS`: **`BLOCKED`**（`V321-DEPLOY-01`：生产可信根 `/etc/zyd-halo/trust_root/master_trust_root.json` 及 OS 身份/只读挂载边界未由独立管理员部署）
  - `QA_ADMISSION_STATUS`: **`BLOCKED`**（`qa_admission_self_signed = false`，不可由隔离测试通过替代生产准入；待 `01_QA` 独立复验代码并待生产可信根独立部署后方可签认）

---

## 1. 复验环境与固定基线检查

```bash
# 1. 拉取并检出固定候选 Commit（以 PR #13 及 GITHUB_SYNC_RECORD.json 为准）
git fetch origin agent/eda-03
git checkout <FINAL_V322_COMMIT_SHA>

# 2. 确认原生工具版本（KiCad 9.0.9 + cryptography Ed25519）
kicad-cli --version    # 预期: 9.0.9
python3 -c "import pcbnew, cryptography; print(pcbnew.Version(), cryptography.__version__)"

# 3. 核对 SHA256SUMS 与运行时零私钥静态审计
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
cd ../../..
grep -rnE "Ed25519PrivateKey|\.sign\(|private_bytes" \
  engineering/eda/EDA-03/tools/ engineering/eda/tools/ engineering/eda/EDA-02/scripts/
# 预期：无任何命中（0 字节输出）
```

---

## 2. 一键运行全部 54 项跨平台与原生安全回归

### 2.1 WSL2 原生 KiCad 9.0.9 52 项回归（POSIX ext4 + 真实 WSL2 DrvFs `9p`）
```bash
# 1. 历史 22 项原生 KiCad 9.0.9 回归
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py

# 2. 19 项 v3.2.0 对抗安全、入口统一与多文件原子事务测试
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v320_security_and_entrypoints.py

# 3. 7 项 v3.2.1 路径边界、辅助输出、API 能力句柄与崩溃恢复测试
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v321_path_api_and_boundary.py

# 4. 新增 4 项 v3.2.2 遗留助手 API（V321-API-01）+ POSIX ext4 & WSL2 DrvFs 9p（V321-FS-01）测试
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v322_api_and_fs_security.py

# 5. 一键全量复现与仓内范围隔离校验（52/52）
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```

### 2.2 原生 Windows NTFS 2 项测试（必须在 Windows Host 执行，脚本在非 Windows 环境自动返回 `rc=3 BLOCKED`）
```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
python engineering\eda\EDA-03\tests\test_v322_windows_ntfs_security.py
```

---

## 3. `01_QA` 独立定向复验要点（`QA-D-03` / `QA-D-04` / `V321-DEPLOY-01`）

1. **`QA-D-04`（关闭 `V321-API-01`）**：
   - 在隔离副本中重放 `01_QA` 原始反例：无授权调用 `halo_v2_hybrid_router.add_board_aware_inner_planes_and_stitch()` 对隔离 `engineering/master_r5_r6_r3` PCB 写入 -> **预期抛出 `PermissionError: LEGACY_DIRECT_PCB_WRITE_DISABLED`**，目标 PCB 前后 SHA-256 **100% 相同**；
   - 无 `stage_tx_ctx`、伪造对象、越出 `stage_dir` 或退出 `with` 后已吊销句柄调用 `prune_violating_new_copper()` 与 `prune_dangling_new_copper()` -> **预期全部抛出 `PermissionError`**，目标零字节变化；
   - 在合法 `open_verified_stage_context()` 隔离暂存目录内调用 `prune_violating_new_copper()` 与 `prune_dangling_new_copper()` -> **预期合法修剪新增违规/悬空铜线且 100% 保留遗留 UUID 与侧车文件**。
2. **`QA-D-03`（关闭 `V321-FS-01`）**：
   - **所有文件系统（含 POSIX ext4）**：将辅助输出指向小写/混写受保护文件名（如 `baseline_lock.json`、`Master_Trust_Root.json`、`sha256sums.txt`、`ic01_r1d_qa_admission.json`）-> **预期全部拒绝 `rc=1`**（`AUX_OUTPUT_OVERWRITES_PROTECTED_ARTIFACT_FORBIDDEN`），零字节变化；
   - **POSIX ext4**：验证 `is_path_on_case_insensitive_fs("/tmp/...") == False`，且隔离沙箱下合法大小写路径（如 `Engineering/MyNotes.json`、`CONTRACTS/custom.json`）正常放行（`rc=0`）；
   - **真实 WSL2 DrvFs (`9p` / `aname=drvfs`) 与真实 Windows NTFS**：验证 `is_path_on_case_insensitive_fs()` 返回 `True`；全部 5 类混写正式路径（`CONTRACTS/baseline_lock.json`、`Engineering/Master_R5_R6_R3/...`、`Engineering/EDA/BASELINE_LOCKED/...` 等）与混写工作树包含关系均被识别拦截，目标零字节变化；同时合法沙箱输出 `rc=0`。
3. **`V321-DEPLOY-01`（生产部署最小交接与四层边界验收）**：
   - 核验 [`PRODUCTION_DEPLOYMENT_HANDOFF.md`](PRODUCTION_DEPLOYMENT_HANDOFF.md) 与 [`evidence/HOST_READONLY_DIAGNOSIS.json`](evidence/HOST_READONLY_DIAGNOSIS.json)；
   - 核验默认生产模式在当前未部署环境下稳定 fail-closed 返回 **`rc=3`** (`PRODUCTION_TRUST_ROOT_UNDEPLOYED`)；
   - 在独立 `INFRA` 按第 3 节清单完成部署前，保持 `DEPLOYMENT_STATUS = BLOCKED` 与 `QA_ADMISSION_STATUS = BLOCKED`。

---

## 4. 剩余阻塞项

1. **`V321-DEPLOY-01`（`BLOCKED`）**：独立 `00_MASTER` 离线生产 Ed25519 密钥与 `INFRA` root 只读原生 POSIX `/etc/zyd-halo/trust_root/master_trust_root.json`、非特权 `halo_exec` 账号、正式工程只读挂载与 `/var/lib/zyd-halo/` 账本目录尚未部署（详见 [`PRODUCTION_DEPLOYMENT_HANDOFF.md`](PRODUCTION_DEPLOYMENT_HANDOFF.md) 与 [`PRODUCTION_DEPLOYMENT_BLOCKERS.json`](PRODUCTION_DEPLOYMENT_BLOCKERS.json)）。
2. **正式硬件布线门禁**：在生产部署验收通过、`01_QA` 独立签发 `QA_ADMISSION.json (PASS)` 且 `00_MASTER` 发布正式 `SNAP-1` 前，维持严格禁止正式 PCB 布线。
