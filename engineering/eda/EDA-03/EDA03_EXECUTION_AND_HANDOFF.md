# ZYD HALO｜06_EDA (`EDA-03` / IC01-R1-D-06) 安全准入定向闭环与 `01_QA` 独立复验申请 (`v3.2.1`)

- **执行任务**：`IC01-R1-D-06`（定向关闭 `01_QA` `9a023b40` 实证缺陷 `V320-PATH-01`、`V320-PATH-02`、`V320-API-03`，并保留 `V311-TRUST-01`、`V311-CLI-02` 与 `V320-DEPLOY-01` 诚实阻塞态）
- **候选分支与 PR**：`agent/eda-03`（Open PR `#13`；零修改 `engineering/eda/` 以外文件）
- **四维独立裁定**：
  - **`CODE`**：**`PASS`**（`V320-PATH-01/02`、`V320-API-03` 及历史 `V311-TRUST-01`/`V311-CLI-02` 全部源码闭环）
  - **`ISOLATED_TEST`**：**`PASS`**（`48/48` 原生 KiCad `9.0.9` 隔离安全与回归全部实测 `rc=0`）
  - **`DEPLOYMENT`**：**`BLOCKED`**（`V320-DEPLOY-01`：独立 root 只读原生 POSIX `/etc/zyd-halo/trust_root/master_trust_root.json` 未由独立管理员部署，默认生产模式实证 fail-closed `rc=3`）
  - **`QA_ADMISSION`**：**`WAIT_INPUT`**（`qa_admission_self_signed = false`，待 `01_QA` 独立复验并签发准入）

## 统一缺陷闭环与验证映射
完整真实写入入口与三类安全边界设计见 [`WRITE_ENTRYPOINT_AND_DEFECT_MAP.json`](WRITE_ENTRYPOINT_AND_DEFECT_MAP.json)、[`DEFECT_CLOSURE_MATRIX.json`](DEFECT_CLOSURE_MATRIX.json) 与 [`TRUST_MODEL_AND_BOUNDARY.md`](TRUST_MODEL_AND_BOUNDARY.md)。

| 缺陷编号 | 严重度 | 核心统一整改 | 实测结果 | 闭环状态 |
| :--- | :---: | :--- | :--- | :--- |
| **`V320-PATH-01`** | BLOCKER | `validate_isolated_sandbox_path()` 严格临时目录白名单 + 多信号 `.git`/worktree 检测 + 全量非 EDA 受保护路径 + 防符号链接/硬链接 | `SEC-D01` (`16/16`), `SEC-D02` (5 CLI + sibling worktree 均 `rc=1`), `SEC-D03` (symlink/hardlink/worktree 均 `rc=1`) | 代码已关闭，待 `01_QA` 复验 |
| **`V320-PATH-02`** | HIGH | `validate_auxiliary_output_path()` + `safe_write_auxiliary_file()`（POSIX `dir_fd`/`O_NOFOLLOW`/inode 锚定）+ `ReplayLedger` 非账本防覆写 + 事务/恢复越界与篡改备份拦截 | `SEC-D04` (`freeze-manifest`/`export`/`--report`/`--replay-ledger`/`check-mech`/`check-drc`/`sipi_router`/`mechanical_guard`/`qa_bridge` 均 `rc=1` 零变更), `SEC-D06` (`PASS`) | 代码已关闭，待 `01_QA` 复验 |
| **`V320-API-03`** | MEDIUM | `StageTransactionContext` 禁用公开构造，改为受注册表管控且退出即吊销的 `open_verified_stage_context()`；`router_6l_hdi.py` 入口及 `SaveBoard` 前双重校验；`eda02_harness.force_refill_zones_kicad9()` 绑定严格沙箱白名单 | `SEC-D05` (`PASS`，0 字节漂移) | 代码已关闭，待 `01_QA` 复验 |
| **`V320-DEPLOY-01`** | BLOCKER | 保持生产模式 fail-closed `rc=3`，新增抗硬链接与原生 POSIX vs WSL DrvFs/9p 挂载检查 | `SEC-A01` + `SEC-D07` (`PASS`) | 软件守卫已验；生产部署保持 **`BLOCKED`** |
| **`V311-TRUST-01` / `V311-CLI-02` / 历史 22 项** | BLOCKER/HIGH | 全部保留并在 `v3.2.1` 下全量复跑 | `22/22` + `14/14` + `5/5` (`rc=0`) | 完整保留通过 |

## `01_QA` 独立复验命令
```bash
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```
