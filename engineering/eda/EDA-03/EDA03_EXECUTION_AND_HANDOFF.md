# ZYD HALO｜06_EDA (`EDA-03` / IC01-R1-E-06) 安全准入定向闭环与最小生产部署交接 (`v3.2.2`)

- **执行任务**：`IC01-R1-E-06`（定向关闭 `01_QA` `47e51214` 实证缺陷 `V321-API-01` 与 `V321-FS-01`，交付 `V321-DEPLOY-01` 最小可执行生产部署交接，零退化保留全部 48 项既有测试）
- **候选分支与 PR**：`agent/eda-03`（Open PR `#13`；零修改 `engineering/eda/` 以外文件；不合并 `main`、不 force push）
- **四轴独立裁定**：
  - **`CODE_STATUS`**：**`PASS`**（`V321-API-01`、`V321-FS-01` 及全部历史安全缺陷源码闭环）
  - **`ISOLATED_TEST_STATUS`**：**`PASS`**（`54/54`：WSL2 原生 KiCad `9.0.9` `52/52` 含 POSIX ext4 + 真实 DrvFs `9p`，加真实 Native Windows NTFS `2/2`，全部实测 `rc=0`）
  - **`DEPLOYMENT_STATUS`**：**`BLOCKED`**（`V321-DEPLOY-01`：独立生产可信根 `/etc/zyd-halo/trust_root/master_trust_root.json` 与 OS 身份/只读挂载隔离未由独立管理员部署，默认正式模式实证 fail-closed `rc=3`）
  - **`QA_ADMISSION_STATUS`**：**`BLOCKED`**（`qa_admission_self_signed = false`；生产可信根未部署且待 `01_QA` 独立复验签认，禁止以隔离测试通过替代生产准入）

## 统一缺陷闭环与验证映射
完整真实写入入口、四层权限边界与最小部署交接见 [`WRITE_ENTRYPOINT_AND_DEFECT_MAP.json`](WRITE_ENTRYPOINT_AND_DEFECT_MAP.json)、[`DEFECT_CLOSURE_MATRIX.json`](DEFECT_CLOSURE_MATRIX.json)、[`PRODUCTION_DEPLOYMENT_HANDOFF.md`](PRODUCTION_DEPLOYMENT_HANDOFF.md) 与 [`PRODUCTION_DEPLOYMENT_BLOCKERS.json`](PRODUCTION_DEPLOYMENT_BLOCKERS.json)。

| 缺陷编号 | QA 编号 / 严重度 | 核心定向整改 | 实测结果 | 闭环状态 |
| :--- | :---: | :--- | :--- | :--- |
| **`V321-API-01`** | `QA-D-04` / HIGH | `add_board_aware_inner_planes_and_stitch()` 永久禁用（`PermissionError: LEGACY_DIRECT_PCB_WRITE_DISABLED`）；`prune_violating_new_copper()` 与 `prune_dangling_new_copper()` 接入既有 `StageTransactionContext` 入口及 `SaveBoard` 前双校验 + 原子侧车写；`halo_v3_sipi_router.py` 传入合法上下文 | `SEC-E01`（复现 `QA-D-04` 反例与无/伪/越界上下文全部 `PermissionError`，0 字节漂移）、`SEC-E02`（合法隔离暂存修剪违规与悬空铜线且退出即吊销） | 代码已关闭，待 `01_QA` 复验 |
| **`V321-FS-01`** | `QA-D-03` / MEDIUM | `PROTECTED_AUX_BASENAMES` 全平台大小写无关拦截；新增基于真实文件系统语义的 `is_path_on_case_insensitive_fs()`（Windows NTFS + Linux 同设备 `samefile` 探测与 `/proc/mounts` `9p/drvfs` 识别）驱动路径保护与工作树包含判断，保留 POSIX `ext4` 大小写敏感合法行为 | `SEC-E03`（POSIX `ext4` `ci=False` + 保护文件名拒绝 + 合法大小写路径 `rc=0`）、`SEC-E04`（真实 WSL2 DrvFs `9p` `ci=True` + 5/5 混写保护拦截 + 合法输出 `rc=0`）、`SEC-E05A/B`（真实 Native Windows NTFS `2/2 PASS`） | 代码已关闭，待 `01_QA` 复验 |
| **`V321-DEPLOY-01`** | `V320-DEPLOY-01` / BLOCKER | 输出只读宿主诊断 `HOST_READONLY_DIAGNOSIS.json` 与最小可执行交接 `PRODUCTION_DEPLOYMENT_HANDOFF.md`（方案差异、INFRA 清单、签发/撤销/回滚、四层边界与 QA 验收判据）；未自部署生产根 | 生产模式 fail-closed `rc=3` (`PRODUCTION_TRUST_ROOT_UNDEPLOYED`) | 最小交接已交付；部署与生产准入保持 **`BLOCKED`** |
| **历史 48 项安全与功能基线** | `V311-TRUST-01` / `V311-CLI-02` / `V320-PATH-01/02` / `V320-API-03` / `T1..T22` | 完整保留并在 `v3.2.2` 下全量复跑 | `22/22` + `14/14` + `5/5` + `7/7` (`rc=0`) | 零退化保留通过 |

## `01_QA` 独立复验命令
```bash
# WSL2 原生 KiCad 9.0.9（52/52）
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
cd ../../.. && PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```
```powershell
# 原生 Windows NTFS（2/2）
$env:PYTHONDONTWRITEBYTECODE='1'; python engineering\eda\EDA-03\tests\test_v322_windows_ntfs_security.py
```
