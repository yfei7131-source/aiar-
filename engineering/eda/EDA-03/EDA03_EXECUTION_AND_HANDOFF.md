# ZYD HALO｜06_EDA (`EDA-03` / IC01-R1-C) 安全闭环与 `01_QA` 独立准入交接单 (`v3.2.0`)

- **执行任务**：`IC01-R1-C-06`（定向关闭 `01_QA` `4bd8abcdc` 实证复现的 `V311-TRUST-01` 与 `V311-CLI-02` 两项缺陷，交付 `HALO EDA Executor v3.2.0` 候选版）
- **候选分支与 PR**：`agent/eda-03`（Open PR `#13`: `https://github.com/yfei7131-source/aiar-/pull/13`；独立 worktree；**零修改 `engineering/eda/` 以外任何文件**）
- **治理状态分层声明**（严格区分代码整改、生产部署与 QA 准入）：
  - **两项实证缺陷代码闭环**：**`PASS`**（`V311-TRUST-01`、`V311-CLI-02` 已在 `v3.2.0` 源码中彻底关闭，历史 5 项缺陷保护完整保留）
  - **原生 KiCad `9.0.9` 回归与对抗性测试**：**`PASS` (`41/41`)**（历史 22/22 回归 + 14/14 对抗安全与修改入口封口 + 5/5 多文件原子事务与崩溃恢复，全部实测 `rc=0`）
  - **正式生产可信根部署**：**`BLOCKED`**（本地主机未由独立管理员与 `00_MASTER` 部署 root 只读 `/etc/zyd-halo/trust_root/master_trust_root.json`；执行器默认生产模式已实证 fail-closed 返回 `rc=3` `PRODUCTION_TRUST_ROOT_UNDEPLOYED`；`06_EDA` 严禁自生成或自部署生产可信根）
  - **`01_QA` 独立安全准入**：**`WAIT_INPUT`**（`qa_admission_self_signed = false`，隔离测试通过不等同于正式生产准入，严禁在 `01_QA` 独立签认与 `00_MASTER` 发布 `SNAP-1` 前执行正式 PCB 布线）

---

## 1. 固定输入与只读锚点核验

| 锚点 | Commit / SHA | 核验状态 |
| :--- | :--- | :---: |
| 中央管理 `main` (`IC01-R1-B`) | `a31048136ead71a37c71d03144a5169e0b8bf92b` | ✅ |
| `06_EDA` 整改前基线 (`v3.1.1`) | `2f10094287a22597fafaa8f1b5ff03bcb714f80b` | ✅ |
| `01_QA` 独立实证复测输入 | `4bd8abcdc814e5bc62783452b7a6b22d495df809` | ✅ |
| `00_MASTER` 只读参考版本 | `ab28e60cec9fb773c69b2308f06a00530b010cae` | ✅ |
| R2 历史测试件归档 ZIP | SHA-256 `9390b670e8f78ac87962cf6e0ba42ee812a2922bb6b618d2293c9c66744422df` (`3,358,738 B`) | ✅ |

---

## 2. 两项实证缺陷闭环总表

| 缺陷编号 | 严重度 | 实证复现路径 (`01_QA` `4bd8abcdc`) | `v3.2.0` 核心整改 | 实测验证结果 | 状态 |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`V311-TRUST-01`** | **BLOCKER** | `TB-01`（伪造明文 JSON 授权与可信基线删除锁铜 `rc=0`）；`TB-02`（放宽 `.kicad_dru` 到 `0.05 mm` 后自造 `freeze-manifest` 通过） | 新增只读验签核心 `halo_trust_core.py`（仅导入 `Ed25519PublicKey`，运行时 0 私钥/签名代码）；固定 OS 保护路径 `/etc/zyd-halo/trust_root/master_trust_root.json`（未部署 fail-closed `rc=3`）；三大清单强制分域 Ed25519 验签（0 降级回退）；持久化锁保护防重放账本；严格隔离生产与 `--isolated-test-mode` | `SEC-A01..A08` (`8/8 PASS`) + `TX-C05` (`PASS`)；`TB-01`/`TB-02` 在生产模式 `rc=3`、隔离模式 `rc=1` 零漂移拦截 | **代码已关闭**；生产部署 `BLOCKED`；待 `01_QA` 独立准入 |
| **`V311-CLI-02`** | **HIGH** | `TB-05`（`halo_eda_exec.py place --no-rollback`、`edit-sch`、`route-region` 及旧路由器/脚本绕过 `v3.1.1` 管控直接改写工程） | 新增统一 7 阶段受控管线 `halo_unified_mutations.py`；永久移除 `--no-rollback`/`--no-drc`；`place`/`edit-sch`/`route-region`/`apply-patch`/`sipi_router` 全部强制 Ed25519 验签、防重放、KiCad 9 原生 DRC/ERC/一致性/原理图网表拓扑校验与多文件 WAL 原子事务回滚；锁定 `router_6l_hdi.py` 直接写入；硬禁用全部旧直接写脚本 | `SEC-B01..B06` (`6/6 PASS`) + `TX-C01..C04` (`4/4 PASS`) + `MUTATION_ENTRYPOINT_AUDIT.json`（0 个未受控写入入口） | **代码已关闭**；待 `01_QA` 独立准入 |

---

## 3. 原生 KiCad 9.0.9 全量测试统计

- **历史 22 项原生回归**（[`evidence/NATIVE_REGRESSION_RESULTS.json`](evidence/NATIVE_REGRESSION_RESULTS.json)）：**`22/22` PASS**（`exit_code=0`，耗时 `99.64s`；原 `v3.1.1` 结果完整保留于 [`evidence/v311_2f10094_historical_22_results.json`](evidence/v311_2f10094_historical_22_results.json)，夹具签名迁移差异记录于 [`FIXTURE_MIGRATION_AND_DIFF.json`](FIXTURE_MIGRATION_AND_DIFF.json)）
- **新增对抗安全与修改入口封口**（[`evidence/AUTHORIZATION_NEGATIVE_TESTS.json`](evidence/AUTHORIZATION_NEGATIVE_TESTS.json)）：**`14/14` PASS**（`exit_code=0`，耗时 `53.65s`）
- **新增多文件原子事务与崩溃恢复**（[`evidence/ATOMIC_TRANSACTION_RETEST.json`](evidence/ATOMIC_TRANSACTION_RETEST.json)）：**`5/5` PASS**（`exit_code=0`）

---

## 4. `01_QA` 独立准入复验入口

详见 [`QA_INDEPENDENT_ADMISSION_GUIDE.md`](QA_INDEPENDENT_ADMISSION_GUIDE.md)、[`QA_HANDOFF.json`](QA_HANDOFF.json) 与 [`PRODUCTION_DEPLOYMENT_BLOCKERS.json`](PRODUCTION_DEPLOYMENT_BLOCKERS.json)：

```bash
cd engineering/eda/EDA-03 && sha256sum -c SHA256SUMS.txt
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_patch_engine_v3_admission.py
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/tests/test_v320_security_and_entrypoints.py
PYTHONDONTWRITEBYTECODE=1 python3 engineering/eda/EDA-03/scripts/repro_eda03_phase_ab.py
```
